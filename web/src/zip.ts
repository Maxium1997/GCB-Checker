// 在既有的 ZIP（R2 上的 GCBChecker.zip）尾端加入一個不壓縮的檔案（config.json），
// 只重寫中央目錄，不必解壓或重新壓縮整個 EXE。

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();

export function crc32(data: Uint8Array): number {
  let c = 0xffffffff;
  for (const b of data) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export interface ZipTail {
  cdOffset: number;
  cdSize: number;
  entries: number;
  /** EOCD 之後的註解長度不處理；ZIP64 不支援。 */
}

export function findEocd(tail: Uint8Array, tailStart: number): ZipTail {
  const v = new DataView(tail.buffer, tail.byteOffset, tail.byteLength);
  for (let i = tail.length - 22; i >= 0; i--) {
    if (v.getUint32(i, true) === 0x06054b50) {
      const entries = v.getUint16(i + 10, true);
      const cdSize = v.getUint32(i + 12, true);
      const cdOffset = v.getUint32(i + 16, true);
      if (cdOffset === 0xffffffff || entries === 0xffff) throw new Error("不支援 ZIP64");
      if (cdOffset + cdSize !== tailStart + i) throw new Error("ZIP 中央目錄位置不符");
      return { cdOffset, cdSize, entries };
    }
  }
  throw new Error("找不到 ZIP 結尾");
}

/** 中央目錄中所有檔名共同的最上層資料夾（例如 "GCBChecker/"），沒有則為空字串。 */
export function commonFolder(cd: Uint8Array): string {
  const v = new DataView(cd.buffer, cd.byteOffset, cd.byteLength);
  const dec = new TextDecoder();
  let prefix: string | null = null;
  let p = 0;
  while (p + 46 <= cd.length && v.getUint32(p, true) === 0x02014b50) {
    const nameLen = v.getUint16(p + 28, true);
    const extraLen = v.getUint16(p + 30, true);
    const commentLen = v.getUint16(p + 32, true);
    const name = dec.decode(cd.subarray(p + 46, p + 46 + nameLen));
    const slash = name.indexOf("/");
    const top = slash > 0 ? name.slice(0, slash + 1) : "";
    if (prefix === null) prefix = top;
    else if (prefix !== top) return "";
    p += 46 + nameLen + extraLen + commentLen;
  }
  return prefix ?? "";
}

function dosDateTime(d: Date): [number, number] {
  const time = (d.getUTCHours() << 11) | (d.getUTCMinutes() << 5) | Math.floor(d.getUTCSeconds() / 2);
  const date = ((d.getUTCFullYear() - 1980) << 9) | ((d.getUTCMonth() + 1) << 5) | d.getUTCDate();
  return [time, date];
}

/** 產生要接在原 ZIP 前段（0..cdOffset）後面的位元組：新檔案的 local header＋內容、原中央目錄、新目錄項、新 EOCD。 */
export function buildAppendTail(z: ZipTail, cd: Uint8Array, name: string, content: Uint8Array, now = new Date()): Uint8Array {
  const nameBytes = new TextEncoder().encode(name);
  const crc = crc32(content);
  const [time, date] = dosDateTime(now);
  const flags = 0x0800; // 檔名為 UTF-8

  const local = new Uint8Array(30 + nameBytes.length);
  const lv = new DataView(local.buffer);
  lv.setUint32(0, 0x04034b50, true);
  lv.setUint16(4, 20, true);
  lv.setUint16(6, flags, true);
  lv.setUint16(8, 0, true);
  lv.setUint16(10, time, true);
  lv.setUint16(12, date, true);
  lv.setUint32(14, crc, true);
  lv.setUint32(18, content.length, true);
  lv.setUint32(22, content.length, true);
  lv.setUint16(26, nameBytes.length, true);
  lv.setUint16(28, 0, true);
  local.set(nameBytes, 30);

  const entry = new Uint8Array(46 + nameBytes.length);
  const ev = new DataView(entry.buffer);
  ev.setUint32(0, 0x02014b50, true);
  ev.setUint16(4, 20, true);
  ev.setUint16(6, 20, true);
  ev.setUint16(8, flags, true);
  ev.setUint16(10, 0, true);
  ev.setUint16(12, time, true);
  ev.setUint16(14, date, true);
  ev.setUint32(16, crc, true);
  ev.setUint32(20, content.length, true);
  ev.setUint32(24, content.length, true);
  ev.setUint16(28, nameBytes.length, true);
  ev.setUint32(42, z.cdOffset, true);
  entry.set(nameBytes, 46);

  const newCdOffset = z.cdOffset + local.length + content.length;
  const newCdSize = z.cdSize + entry.length;
  const eocd = new Uint8Array(22);
  const qv = new DataView(eocd.buffer);
  qv.setUint32(0, 0x06054b50, true);
  qv.setUint16(8, z.entries + 1, true);
  qv.setUint16(10, z.entries + 1, true);
  qv.setUint32(12, newCdSize, true);
  qv.setUint32(16, newCdOffset, true);

  const out = new Uint8Array(local.length + content.length + cd.length + entry.length + eocd.length);
  let o = 0;
  for (const part of [local, content, cd, entry, eocd]) {
    out.set(part, o);
    o += part.length;
  }
  return out;
}

export const AGENT_KEY = "agent/GCBChecker.zip";

/** 從 R2 讀出代理程式 ZIP，串流回傳並在尾端加入 config.json。 */
export async function agentZipWithConfig(bucket: R2Bucket, config: object): Promise<Response | null> {
  const head = await bucket.head(AGENT_KEY);
  if (!head) return null;
  const size = head.size;
  const tailLen = Math.min(size, 65557);
  const tailObj = await bucket.get(AGENT_KEY, { range: { offset: size - tailLen, length: tailLen } });
  if (!tailObj) return null;
  const tail = new Uint8Array(await tailObj.arrayBuffer());
  const z = findEocd(tail, size - tailLen);
  const cdObj = await bucket.get(AGENT_KEY, { range: { offset: z.cdOffset, length: z.cdSize } });
  if (!cdObj) return null;
  const cd = new Uint8Array(await cdObj.arrayBuffer());
  const folder = commonFolder(cd);
  const content = new TextEncoder().encode(JSON.stringify(config, null, 2) + "\n");
  const extra = buildAppendTail(z, cd, `${folder}config.json`, content);

  const body = await bucket.get(AGENT_KEY, { range: { offset: 0, length: z.cdOffset } });
  if (!body) return null;
  const { readable, writable } = new FixedLengthStream(z.cdOffset + extra.length);
  (async () => {
    await body.body.pipeTo(writable, { preventClose: true });
    const w = writable.getWriter();
    await w.write(extra);
    await w.close();
  })().catch(() => {});
  return new Response(readable, { headers: { "content-type": "application/zip" } });
}
