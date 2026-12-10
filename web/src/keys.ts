// 單位回報金鑰：gcb1.<單位代號>.<版本>.<HMAC>。不存資料庫；換發時把 key_version 加一，舊金鑰即失效。

const enc = new TextEncoder();

async function mac(secret: string, msg: string): Promise<string> {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, enc.encode(msg)));
  let s = "";
  for (const b of sig.slice(0, 24)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export async function makeUnitKey(secret: string, unitId: string, version: number): Promise<string> {
  if (!secret) throw new Error("REPORT_KEY_SECRET 未設定");
  return `gcb1.${unitId}.${version}.${await mac(secret, `${unitId}.${version}`)}`;
}

export interface ParsedKey {
  unitId: string;
  version: number;
}

export async function verifyUnitKey(secret: string, token: string): Promise<ParsedKey | null> {
  if (!secret) return null;
  const m = /^gcb1\.([a-z0-9-]{1,40})\.(\d{1,6})\.([A-Za-z0-9_-]{32})$/.exec(token);
  if (!m) return null;
  const version = Number(m[2]);
  const expected = await mac(secret, `${m[1]}.${version}`);
  if (!timingSafeEqual(expected, m[3])) return null;
  return { unitId: m[1], version };
}

function timingSafeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}
