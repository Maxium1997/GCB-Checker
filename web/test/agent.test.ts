import { afterEach, describe, expect, it, vi } from "vitest";
import { SELF, env } from "cloudflare:test";
import { BASE, createUnit, get, payload } from "./helpers";
import { syncAgentFromGitHub, agentInfo } from "../src/agent";

afterEach(() => vi.restoreAllMocks());

describe("從 GitHub 同步檢測程式", () => {
  it("下載 Release 資產並只在更新時重抓", async () => {
    const zip = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 1, 2, 3, 4]);
    const sha = [...new Uint8Array(await crypto.subtle.digest("SHA-256", zip))].map((b) => b.toString(16).padStart(2, "0")).join("");
    let asset = { id: 7, name: "GCBChecker.zip", size: zip.length, updated_at: "2026-12-10T00:00:00Z", digest: `sha256:${sha}`, browser_download_url: "https://github.com/x/GCBChecker.zip" };
    const calls: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input instanceof Request ? input.url : input);
      calls.push(url);
      if (url.includes("/releases/tags/agent-latest")) return Response.json({ assets: [asset] });
      return new Response(zip, { headers: { "content-length": String(zip.length) } });
    });
    expect(await syncAgentFromGitHub(env)).toMatchObject({ status: "updated" });
    const info = await agentInfo(env);
    expect(info).toMatchObject({ sha256: sha, size: 8 });
    expect(await syncAgentFromGitHub(env)).toMatchObject({ status: "unchanged" });
    expect(calls.filter((u) => u.endsWith("GCBChecker.zip"))).toHaveLength(1);
    asset = { ...asset, updated_at: "2026-12-11T00:00:00Z" };
    expect(await syncAgentFromGitHub(env)).toMatchObject({ status: "updated" });
    const dl = await SELF.fetch(BASE + "/download/GCBChecker.zip");
    expect(new Uint8Array(await dl.arrayBuffer())).toEqual(zip);
  });

  it("讀取 SHA256SUMS.txt 記下 EXE 雜湊，且與 zip 不符時不上架", async () => {
    const zip = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 5, 6]);
    const sha = [...new Uint8Array(await crypto.subtle.digest("SHA-256", zip))].map((b) => b.toString(16).padStart(2, "0")).join("");
    const exe = "ef".repeat(32);
    let sums = `${exe}  GCBChecker.exe\n${sha}  GCBChecker.zip\n`;
    const assets = [
      { id: 9, name: "GCBChecker.zip", size: zip.length, updated_at: "2026-12-13T00:00:00Z", digest: `sha256:${sha}`, browser_download_url: "https://github.com/x/GCBChecker.zip" },
      { id: 10, name: "SHA256SUMS.txt", size: 10, updated_at: "2026-12-13T00:00:00Z", digest: null, browser_download_url: "https://github.com/x/SHA256SUMS.txt" },
    ];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input instanceof Request ? input.url : input);
      if (url.includes("/releases/tags/agent-latest")) return Response.json({ assets });
      if (url.endsWith("SHA256SUMS.txt")) return new Response(sums);
      return new Response(zip);
    });
    expect(await syncAgentFromGitHub(env)).toMatchObject({ status: "updated" });
    expect(await agentInfo(env)).toMatchObject({ sha256: sha, exeSha256: exe });
    sums = `${exe}  GCBChecker.exe\n${"0".repeat(64)}  GCBChecker.zip\n`;
    expect(await syncAgentFromGitHub(env, true)).toMatchObject({ status: "error", message: "SHA256SUMS 與 zip 不符，未更新" });
  });

  it("SHA-256 不符時不上架", async () => {
    const zip = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 9, 9]);
    const asset = { id: 8, name: "GCBChecker.zip", size: zip.length, updated_at: "2026-12-12T00:00:00Z", digest: "sha256:" + "0".repeat(64), browser_download_url: "https://github.com/x/GCBChecker.zip" };
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input instanceof Request ? input.url : input);
      if (url.includes("/releases/tags/agent-latest")) return Response.json({ assets: [asset] });
      return new Response(zip);
    });
    expect(await syncAgentFromGitHub(env)).toMatchObject({ status: "error", message: "SHA-256 不符，未更新" });
    expect(await agentInfo(env)).toBeNull();
  });

  it("沒有 Release 時不動既有檔案", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("", { status: 404 }));
    expect(await syncAgentFromGitHub(env)).toMatchObject({ status: "missing" });
  });
});

describe("上傳離線檢測報告", () => {
  it("單位管理者上傳多個 JSON，逐檔顯示結果；檢視者不能上傳", async () => {
    await createUnit();
    await env.DB.prepare("INSERT INTO unit_members VALUES ('unit-a', 'v@example.com', 'admin')").run();
    await env.DB.prepare("INSERT INTO unit_members VALUES ('unit-a', 'w@example.com', 'viewer')").run();
    const vf = new FormData();
    vf.append("files", new File([JSON.stringify(payload())], "x.json"));
    expect((await SELF.fetch(BASE + "/manage/units/unit-a/reports", { method: "POST", headers: { "x-dev-user": "w@example.com", origin: BASE }, body: vf })).status).toBe(403);
    const fd = new FormData();
    fd.append("files", new File([JSON.stringify(payload())], "Report_A.json"));
    fd.append("files", new File([JSON.stringify(payload({ hostname: "PC-009", guid: "9" }))], "Report_B.json"));
    fd.append("files", new File(["not json"], "bad.json"));
    const res = await SELF.fetch(BASE + "/manage/units/unit-a/reports", { method: "POST", headers: { "x-dev-user": "v@example.com", origin: BASE }, body: fd });
    expect(res.status).toBe(200);
    const html = await res.text();
    expect(html.match(/已匯入/g)).toHaveLength(2);
    expect(html).toContain("不是檢測報告 JSON");
    const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM scans WHERE unit_id='unit-a'").first<{ n: number }>();
    expect(n?.n).toBe(2);
    const other = new FormData();
    other.append("files", new File([JSON.stringify(payload())], "x.json"));
    expect((await SELF.fetch(BASE + "/manage/units/unit-a/reports", { method: "POST", headers: { "x-dev-user": "x@example.com", origin: BASE }, body: other })).status).toBe(403);
  });
});

describe("導覽列", () => {
  it("每頁導覽列相同，登入狀態一致", async () => {
    await createUnit();
    const navOf = async (path: string, user?: string) => {
      const res = await SELF.fetch(BASE + path, { headers: user === undefined ? {} : { "x-dev-user": user } });
      const h = await res.text();
      return h.slice(h.indexOf("<header>"), h.indexOf("</header>")).replace(/ class="on" aria-current="page"/g, "");
    };
    const pages = ["/", "/download", "/docs", "/manage", "/manage/units/unit-a", "/manage/agent", "/no-such-page"];
    const navs = await Promise.all(pages.map((p) => navOf(p)));
    for (const n of navs) expect(n).toBe(navs[0]);
    expect(navs[0]).toContain("admin@example.com");
    expect(navs[0]).toContain("登出");
  });
});
