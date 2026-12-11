// 檢測程式來源：GitHub Release「agent-latest」的 GCBChecker.zip（由 agent 工作流程在 main 建置後發布）。
// 網站每小時與管理者手動觸發時同步到 R2。這是唯一的上架方式：只上架 GitHub 掃描、測試、建置後發布的檔案。
import type { Env } from "./env";
import { AGENT_KEY } from "./zip";

export const GITHUB_REPO = "Maxium1997/GCB-Checker";
export const RELEASE_TAG = "agent-latest";
export const ASSET_NAME = "GCBChecker.zip";
export const SUMS_NAME = "SHA256SUMS.txt";

export interface AgentInfo {
  size: number;
  uploaded: string;
  /** GCBChecker.zip（全部項目版）的 SHA-256 */
  sha256?: string;
  /** GCBChecker.exe 的 SHA-256；各版本 zip 內的 EXE 相同 */
  exeSha256?: string;
}

export async function agentInfo(env: Env): Promise<AgentInfo | null> {
  const head = await env.BUCKET.head(AGENT_KEY);
  if (!head) return null;
  const m = head.customMetadata ?? {};
  return { size: head.size, uploaded: head.uploaded.toISOString(), sha256: m.sha256 || undefined, exeSha256: m.exe_sha256 || undefined };
}

interface ReleaseAsset {
  id: number;
  name: string;
  size: number;
  updated_at: string;
  digest?: string | null;
  browser_download_url: string;
}

export type SyncResult = { status: "updated" | "unchanged"; asset: string } | { status: "missing" | "error"; message: string };

export async function syncAgentFromGitHub(env: Env, force = false): Promise<SyncResult> {
  const headers = { "user-agent": "twgcb-site", accept: "application/vnd.github+json" };
  const rel = await fetch(`https://api.github.com/repos/${GITHUB_REPO}/releases/tags/${RELEASE_TAG}`, { headers });
  if (rel.status === 404) return { status: "missing", message: "GitHub 尚未發布檢測程式" };
  if (!rel.ok) return { status: "error", message: `GitHub ${rel.status}` };
  const body = (await rel.json()) as { assets: ReleaseAsset[] };
  const asset = body.assets.find((a) => a.name === ASSET_NAME);
  if (!asset) return { status: "missing", message: `Release 內沒有 ${ASSET_NAME}` };
  const version = `${asset.id}@${asset.updated_at}`;

  const head = await env.BUCKET.head(AGENT_KEY);
  if (!force && head?.customMetadata?.github_asset === version) return { status: "unchanged", asset: version };

  const dl = await fetch(asset.browser_download_url, { headers: { "user-agent": "twgcb-site" } });
  if (!dl.ok) return { status: "error", message: `下載失敗 ${dl.status}` };
  const buf = await dl.arrayBuffer();
  // 核對 GitHub 為 Release 資產記錄的 SHA-256，不符就不上架
  const sha = [...new Uint8Array(await crypto.subtle.digest("SHA-256", buf))].map((b) => b.toString(16).padStart(2, "0")).join("");
  const expected = asset.digest?.startsWith("sha256:") ? asset.digest.slice(7).toLowerCase() : "";
  if (!expected) return { status: "error", message: "GitHub 未提供 SHA-256，未更新" };
  if (sha !== expected) return { status: "error", message: "SHA-256 不符，未更新" };
  // 建置時一併發布的 SHA256SUMS.txt：取 EXE 的雜湊，並再核對一次 zip
  let exeSha = "";
  const sums = body.assets.find((a) => a.name === SUMS_NAME);
  if (sums) {
    const res = await fetch(sums.browser_download_url, { headers: { "user-agent": "twgcb-site" } });
    if (res.ok) {
      const map = parseSums(await res.text());
      if (map[ASSET_NAME] && map[ASSET_NAME] !== sha) return { status: "error", message: "SHA256SUMS 與 zip 不符，未更新" };
      exeSha = map["GCBChecker.exe"] ?? "";
    }
  }
  await env.BUCKET.put(AGENT_KEY, buf, {
    httpMetadata: { contentType: "application/zip" },
    customMetadata: { source: "github", github_asset: version, sha256: sha, exe_sha256: exeSha },
  });
  return { status: "updated", asset: version };
}

/** 解析「雜湊  檔名」格式，回傳 檔名 → 小寫雜湊。 */
export function parseSums(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const line of text.split(/\r?\n/)) {
    const m = /^([0-9a-fA-F]{64})\s+\*?(\S+)\s*$/.exec(line.trim());
    if (m) out[m[2]] = m[1].toLowerCase();
  }
  return out;
}
