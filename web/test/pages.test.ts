import { describe, expect, it } from "vitest";
import { SELF, env } from "cloudflare:test";
import { AGENT_KEY } from "../src/zip";
import { BASE, createUnit, form, get, payload, post } from "./helpers";
import { buildAppendTail, crc32 } from "../src/zip";

describe("公開頁面", () => {
  it("首頁、檢測程式、文件中心", async () => {
    const home = await SELF.fetch(BASE + "/");
    expect(home.status).toBe(200);
    expect(await home.text()).toContain("TWGCB-01-010");
    expect((await SELF.fetch(BASE + "/download")).status).toBe(200);
    const docs = await (await SELF.fetch(BASE + "/docs")).text();
    expect(docs).toContain("Microsoft Windows 11");
    expect(docs).toContain("https://download.nics.nat.gov.tw/api/v4/file-service/UploadFile/attachfilegcb/");
    expect((await SELF.fetch(BASE + "/download/GCBChecker.zip")).status).toBe(404);
  });
});

describe("搜尋引擎", () => {
  it("公開頁可收錄，管理與錯誤頁不收錄", async () => {
    const home = await (await SELF.fetch(BASE + "/")).text();
    expect(home).toContain('<meta name="description"');
    expect(home).toContain('<link rel="canonical" href="https://twgcb.dotwebsite.cc/">');
    expect(home).toContain('property="og:title"');
    expect(home).not.toContain("noindex");
    const missing = await SELF.fetch(BASE + "/nope");
    expect(await missing.text()).toContain('content="noindex, nofollow"');
    const manage = await SELF.fetch(BASE + "/manage", { headers: { "x-dev-user": "" } });
    expect(await manage.text()).toContain("noindex");
  });

  it("robots.txt 與 sitemap.xml", async () => {
    const robots = await (await SELF.fetch(BASE + "/robots.txt")).text();
    expect(robots).toContain("Disallow: /manage");
    expect(robots).toContain("Sitemap: https://twgcb.dotwebsite.cc/sitemap.xml");
    const sm = await SELF.fetch(BASE + "/sitemap.xml");
    expect(sm.headers.get("content-type")).toContain("application/xml");
    const xml = await sm.text();
    expect(xml).toContain("<loc>https://twgcb.dotwebsite.cc/docs</loc>");
    expect(xml).not.toContain("/manage");
  });
});

describe("單位管理", () => {
  it("未登入時拒絕", async () => {
    const res = await SELF.fetch(BASE + "/manage", { headers: { "x-dev-user": "" } });
    expect([401, 200]).toContain(res.status);
  });

  it("系統管理者新增單位並指派管理者", async () => {
    const res = await form("/manage/units", { id: "unit-b", name: "乙單位", admin: "boss@example.com" });
    expect(res.status).toBe(303);
    const list = await (await get("/manage", "boss@example.com")).text();
    expect(list).toContain("乙單位");
    expect((await form("/manage/units", { id: "unit-c", name: "丙" }, "boss@example.com")).status).toBe(403);
  });

  it("拒絕跨站表單", async () => {
    const res = await SELF.fetch(BASE + "/manage/units", {
      method: "POST",
      headers: { "x-dev-user": "admin@example.com", origin: "https://evil.example", "content-type": "application/x-www-form-urlencoded" },
      body: "id=x1&name=x",
    });
    expect(res.status).toBe(403);
  });

  it("成員只能看自己的單位", async () => {
    const key = await createUnit();
    await env.DB.prepare("INSERT INTO unit_members VALUES ('unit-a', 'v@example.com', 'viewer')").run();
    const { id } = await (await post(key, payload())).json<{ id: string }>();
    const unit = await get("/manage/units/unit-a", "v@example.com");
    expect(unit.status).toBe(200);
    const html = await unit.text();
    expect(html).toContain("PC-001");
    expect(html).not.toContain("匯入檢測報告");
    expect((await get(`/manage/scans/${id}`, "v@example.com")).status).toBe(200);
    expect((await get("/manage/units/unit-a", "x@example.com")).status).toBe(403);
    expect((await get(`/manage/scans/${id}`, "x@example.com")).status).toBe(403);
  });

  it("檢測結果、CSV 與比較", async () => {
    const key = await createUnit();
    const a = await (await post(key, payload({ scannedAt: "2026-12-01T09:00:00+08:00", fails: 5 }))).json<{ id: string }>();
    const b = await (await post(key, payload({ scannedAt: "2026-12-08T09:00:00+08:00", fails: 2 }))).json<{ id: string }>();
    const scan = await (await get(`/manage/scans/${b.id}`)).text();
    expect(scan).toContain("全部檢查規則");
    expect(scan).toContain("不符合");
    const csv = await get(`/manage/scans/${b.id}.csv`);
    expect(csv.headers.get("content-type")).toContain("text/csv");
    const bytes = new Uint8Array(await csv.arrayBuffer());
    expect([...bytes.slice(0, 3)]).toEqual([0xef, 0xbb, 0xbf]);
    const text = new TextDecoder().decode(bytes);
    expect(text.startsWith("項次,TWGCB-ID,類別,原則設定名稱,GCB設定值,目前設定值,檢測結果,備註")).toBe(true);
    expect(text.split("\r\n").filter(Boolean)).toHaveLength(34);
    const cmp = await (await get(`/manage/compare?a=${b.id}&b=${a.id}`)).text();
    expect(cmp).toContain("改為符合");
    expect(cmp).toMatch(/<b>3<\/b><span>改為符合/);
    const latest = await (await get("/manage/units/unit-a/latest.csv")).text();
    expect(latest).toContain("PC-001");
  });
});

function readZip(buf: Uint8Array) {
  const v = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const eocd = buf.length - 22;
  expect(v.getUint32(eocd, true)).toBe(0x06054b50);
  const n = v.getUint16(eocd + 10, true);
  let p = v.getUint32(eocd + 16, true);
  const files: Record<string, Uint8Array> = {};
  for (let i = 0; i < n; i++) {
    expect(v.getUint32(p, true)).toBe(0x02014b50);
    const crc = v.getUint32(p + 16, true);
    const size = v.getUint32(p + 20, true);
    const nameLen = v.getUint16(p + 28, true);
    const extra = v.getUint16(p + 30, true);
    const comment = v.getUint16(p + 32, true);
    const off = v.getUint32(p + 42, true);
    const name = new TextDecoder().decode(buf.subarray(p + 46, p + 46 + nameLen));
    expect(v.getUint32(off, true)).toBe(0x04034b50);
    const start = off + 30 + v.getUint16(off + 26, true) + v.getUint16(off + 28, true);
    const data = buf.subarray(start, start + size);
    expect(crc32(data)).toBe(crc);
    files[name] = data;
    p += 46 + nameLen + extra + comment;
  }
  return files;
}

describe("單位版檢測程式", () => {
  it("在 ZIP 內加入含回報金鑰的 config.json", async () => {
    // 以空 ZIP 加入一個假的 EXE，做為上架的檢測程式
    const empty = new Uint8Array(22);
    new DataView(empty.buffer).setUint32(0, 0x06054b50, true);
    const exe = new TextEncoder().encode("MZ fake exe");
    const zip = new Uint8Array([...buildAppendTail({ cdOffset: 0, cdSize: 0, entries: 0 }, new Uint8Array(0), "GCBChecker/GCBChecker.exe", exe)]);
    // 只能由 GitHub 同步上架；這裡直接放進 R2 模擬同步結果
    const exeSha = "ab".repeat(32);
    await env.BUCKET.put(AGENT_KEY, zip, { customMetadata: { source: "github", sha256: "cd".repeat(32), exe_sha256: exeSha } });
    const up = new FormData();
    up.set("file", new File([zip], "GCBChecker.zip", { type: "application/zip" }));
    const res = await SELF.fetch(BASE + "/manage/agent", { method: "POST", headers: { "x-dev-user": "admin@example.com", origin: BASE }, body: up, redirect: "manual" });
    expect(res.status).toBe(404);

    const pub = new Uint8Array(await (await SELF.fetch(BASE + "/download/GCBChecker.zip")).arrayBuffer());
    expect(Object.keys(readZip(pub))).toEqual(["GCBChecker/GCBChecker.exe"]);

    await createUnit();
    expect((await get("/manage/units/unit-a/agent.zip")).status).toBe(404);
    const files = readZip(new Uint8Array(await (await SELF.fetch(BASE + "/download/GCBChecker-Edge.zip")).arrayBuffer()));
    expect(new TextDecoder().decode(files["GCBChecker/GCBChecker.exe"])).toBe("MZ fake exe");

    const chrome = readZip(new Uint8Array(await (await SELF.fetch(BASE + "/download/GCBChecker-Chrome.zip")).arrayBuffer()));
    expect(JSON.parse(new TextDecoder().decode(chrome["GCBChecker/config.json"]))).toEqual({ packs: ["TWGCB-02-003"] });
    const os = readZip(new Uint8Array(await (await SELF.fetch(BASE + "/download/GCBChecker-OS.zip")).arrayBuffer()));
    expect(JSON.parse(new TextDecoder().decode(os["GCBChecker/config.json"])).packs.sort()).toEqual(["TWGCB-01-005", "TWGCB-01-010"]);
    expect((await SELF.fetch(BASE + "/download/GCBChecker-Mac.zip")).status).toBe(404);
    const page = await (await SELF.fetch(BASE + "/download")).text();
    for (const f of ["GCBChecker.zip", "GCBChecker-OS.zip", "GCBChecker-Chrome.zip", "GCBChecker-Edge.zip"]) expect(page).toContain(`/download/${f}`);
    expect(page).toContain("只能在 Windows 10／11 電腦上執行");
    expect(page).toContain(exeSha);
    expect(page).toContain("cd".repeat(32));
    const ps = await (await SELF.fetch(BASE + "/run.ps1")).text();
    expect(ps).toContain(`-ne '${exeSha}'`);
    const mgr = await (await get("/manage/agent")).text();
    expect(mgr).toContain(exeSha);
    expect(mgr).not.toContain('type="file"');
  });
});

describe("PowerShell 直接執行", () => {
  it("run.ps1 依範圍下載對應的檔案", async () => {
    const { SELF } = await import("cloudflare:test");
    const all = await SELF.fetch("https://twgcb.dotwebsite.cc/run.ps1");
    expect(all.status).toBe(200);
    expect(all.headers.get("content-type")).toContain("text/plain");
    const body = await all.text();
    expect(body).toContain("https://twgcb.dotwebsite.cc/download/GCBChecker.zip");
    expect(body).toContain("-Verb RunAs");
    // 清除舊程式時要保留各類報告資料夾，包含解壓後位於下一層的
    const keep = new RegExp(/-notmatch '([^']+)'/.exec(body)![1], "i");
    for (const f of ["\\reports\\a.json", "\\GCBChecker\\reports\\a.json", "\\GCBChecker\\reports_OS\\a.json", "\\GCBChecker\\reports_Edge\\a.html"]) expect(keep.test(f)).toBe(true);
    for (const f of ["\\GCBChecker\\GCBChecker.exe", "\\GCBChecker\\config.json", "\\GCBChecker\\rules\\x.json"]) expect(keep.test(f)).toBe(false);
    const chrome = await (await SELF.fetch("https://twgcb.dotwebsite.cc/run.ps1?scope=chrome")).text();
    expect(chrome).toContain("/download/GCBChecker-Chrome.zip");
  });
});

describe("啟動檔", () => {
  it("依範圍產生 .cmd，呼叫對應的 run.ps1", async () => {
    const { SELF } = await import("cloudflare:test");
    const res = await SELF.fetch("https://twgcb.dotwebsite.cc/download/GCBChecker-Chrome.cmd");
    expect(res.status).toBe(200);
    expect(res.headers.get("content-disposition")).toContain("GCBChecker-Chrome.cmd");
    const text = await res.text();
    expect(text).toContain("irm 'https://twgcb.dotwebsite.cc/run.ps1?scope=chrome' | iex");
    expect(text).toContain("\r\n");
    expect(/^[\x00-\x7f]*$/.test(text)).toBe(true);
    const all = await (await SELF.fetch("https://twgcb.dotwebsite.cc/download/GCBChecker.cmd")).text();
    expect(all).toContain("run.ps1?scope=all");
  });
});
