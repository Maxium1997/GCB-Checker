import rulesData from "./data/rules.json";
import docsData from "./data/documents.json";

export interface PackInfo {
  pack_id: string;
  sha256: string;
  code: string;
  name: string;
  category: string;
  product: string;
  doc_version: string;
  gpo_version: string;
  /** id → [項次, 類別, 原則設定名稱, GCB設定值] */
  rules: Record<string, [number, string, string, string]>;
}

export interface DocFile {
  name: string;
  sha256: string;
  type: string;
}
export interface DocItem {
  section: string;
  group: string;
  codes: string[];
  title: string;
  version: string;
  date: string;
  files: DocFile[];
}

export const PACKS = (rulesData as unknown as { packs: Record<string, PackInfo> }).packs;
export const DOCS = docsData as { source: string; base: string; checked: string; items: DocItem[] };

export function docUrl(file: DocFile): string {
  return DOCS.base + encodeURIComponent(file.name);
}

export function ruleCount(code: string): number {
  return Object.keys(PACKS[code]?.rules ?? {}).length;
}

/** 下載範圍：全部，或只檢查作業系統／Chrome／Edge。 */
export const SCOPES = {
  all: { label: "全部", file: "GCBChecker.zip", codes: [] as string[] },
  os: { label: "作業系統", file: "GCBChecker-OS.zip", codes: Object.values(PACKS).filter((p) => p.category === "作業系統").map((p) => p.code) },
  chrome: { label: "Google Chrome", file: "GCBChecker-Chrome.zip", codes: Object.values(PACKS).filter((p) => p.product === "chrome").map((p) => p.code) },
  edge: { label: "Microsoft Edge", file: "GCBChecker-Edge.zip", codes: Object.values(PACKS).filter((p) => p.product === "edge").map((p) => p.code) },
};
export type Scope = keyof typeof SCOPES;
export function scopeOf(v: string | undefined | null): Scope {
  return v && v in SCOPES ? (v as Scope) : "all";
}
