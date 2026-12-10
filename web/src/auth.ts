// 管理頁面由 Cloudflare Access 保護；Worker 再驗一次 Access 簽發的 JWT，避免繞過。
import type { Env, User } from "./env";

interface Jwk extends JsonWebKey {
  kid: string;
}
let certCache: { domain: string; at: number; keys: Jwk[] } | null = null;

async function accessKeys(domain: string): Promise<Jwk[]> {
  if (certCache && certCache.domain === domain && Date.now() - certCache.at < 3600_000) return certCache.keys;
  const res = await fetch(`https://${domain}/cdn-cgi/access/certs`);
  if (!res.ok) throw new Error(`Access certs ${res.status}`);
  const body = (await res.json()) as { keys: Jwk[] };
  certCache = { domain, at: Date.now(), keys: body.keys };
  return body.keys;
}

function b64urlDecode(s: string): Uint8Array {
  const pad = s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4);
  const bin = atob(pad);
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}

export async function verifyAccessJwt(token: string, domain: string, aud: string): Promise<string | null> {
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  const header = JSON.parse(new TextDecoder().decode(b64urlDecode(parts[0]))) as { kid?: string; alg?: string };
  if (header.alg !== "RS256") return null;
  const jwk = (await accessKeys(domain)).find((k) => k.kid === header.kid);
  if (!jwk) return null;
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify(
    "RSASSA-PKCS1-v1_5",
    key,
    b64urlDecode(parts[2]),
    new TextEncoder().encode(`${parts[0]}.${parts[1]}`),
  );
  if (!ok) return null;
  const claims = JSON.parse(new TextDecoder().decode(b64urlDecode(parts[1]))) as {
    aud?: string | string[];
    exp?: number;
    nbf?: number;
    iss?: string;
    email?: string;
  };
  const now = Math.floor(Date.now() / 1000);
  const auds = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
  if (!auds.includes(aud)) return null;
  if (!claims.exp || claims.exp < now) return null;
  if (claims.nbf && claims.nbf > now + 60) return null;
  if (claims.iss !== `https://${domain}`) return null;
  return claims.email ? claims.email.toLowerCase() : null;
}

export function superAdmins(env: Env): string[] {
  return (env.SUPER_ADMINS ?? "").split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);
}

export async function currentUser(req: Request, env: Env): Promise<User | null> {
  let email: string | null = null;
  if (env.DEV_USER) {
    email = (req.headers.get("x-dev-user") ?? env.DEV_USER).toLowerCase();
  } else if (env.ACCESS_TEAM_DOMAIN && env.ACCESS_AUD) {
    // /manage 由 Access 帶入標頭；公開頁面則讀 Access 登入後留下的 CF_Authorization cookie，讓導覽列一致顯示登入狀態。
    const cookie = /(?:^|;\s*)CF_Authorization=([^;]+)/.exec(req.headers.get("cookie") ?? "")?.[1];
    const token = req.headers.get("cf-access-jwt-assertion") ?? cookie;
    if (token) email = await verifyAccessJwt(token, env.ACCESS_TEAM_DOMAIN, env.ACCESS_AUD).catch(() => null);
  }
  if (!email) return null;
  return { email, superAdmin: superAdmins(env).includes(email) };
}
