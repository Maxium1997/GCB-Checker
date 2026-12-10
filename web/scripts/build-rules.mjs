// 把 rules/packs/*.json 縮成網站顯示用的 src/data/rules.json（項次、類別、名稱、GCB 設定值）。
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const dir = join(root, "rules", "packs");
const packs = {};
for (const file of readdirSync(dir).filter((f) => f.endsWith(".json")).sort()) {
  const raw = readFileSync(join(dir, file));
  const pack = JSON.parse(raw.toString("utf8"));
  const b = pack.baseline;
  packs[b.code] = {
    pack_id: pack.pack_id,
    sha256: createHash("sha256").update(raw).digest("hex"),
    code: b.code,
    name: b.name,
    category: b.category,
    product: b.product,
    doc_version: b.doc_version,
    gpo_version: b.gpo_version,
    rules: Object.fromEntries(pack.rules.map((r) => [r.id, [r.seq, r.category, r.title, r.expected]])),
  };
}
writeFileSync(join(root, "web", "src", "data", "rules.json"), JSON.stringify({ packs }));
console.log(Object.values(packs).map((p) => `${p.code} ${Object.keys(p.rules).length}`).join("\n"));
