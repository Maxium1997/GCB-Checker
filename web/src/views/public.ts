import { html } from "hono/html";
import { DOCS, PACKS, docUrl, ruleCount } from "../catalog";

export function homePage(agentReady: boolean) {
  const packs = Object.values(PACKS);
  return html`<h1>政府組態基準檢測</h1>
<div class="grid">
<a class="card" href="/download"><h3>下載檢測程式</h3><p>Windows 11／10、Chrome、Edge</p></a>
<a class="card" href="/docs"><h3>文件中心</h3><p>資安院正式文件與部署資源</p></a>
<a class="card" href="/manage"><h3>單位管理</h3><p>檢測結果、比較、回報金鑰</p></a>
</div>
<h2>檢測項目</h2>
<table>
<tr><th>TWGCB-ID</th><th>名稱</th><th>類別</th><th>說明文件版本</th><th class="num">規則數</th></tr>
${packs.map(
  (p) => html`<tr><td class="mono">${p.code}</td><td>${p.name}</td><td>${p.category}</td><td>v${p.doc_version}</td><td class="num">${ruleCount(p.code)}</td></tr>`,
)}
</table>
${agentReady ? "" : html`<p class="mute small">檢測程式尚未上架。</p>`}`;
}

export function downloadPage(agentReady: boolean, updated: string | null) {
  return html`<h1>檢測程式</h1>
<div class="row">
${agentReady
  ? html`<a class="btn" href="/download/GCBChecker.zip">下載 GCBChecker.zip</a>${updated ? html`<span class="mute small">更新：${updated}</span>` : ""}`
  : html`<span class="mute">檢測程式尚未上架。</span>`}
</div>
<h2>使用方式</h2>
<ol class="steps">
<li>解壓縮後，在 <span class="mono">GCBChecker.exe</span> 按右鍵選「以系統管理員身分執行」。</li>
<li>程式自動判斷 Windows 版本與已安裝的 Chrome、Edge，只檢測適用的基準。</li>
<li>報告存在程式旁的 <span class="mono">reports</span> 資料夾：<span class="mono">Report_TWGCB編號 名稱_電腦名稱.csv</span> 與 <span class="mono">.html</span>。</li>
<li>從單位管理頁下載的版本內含單位回報金鑰，連網時會自動把結果回報到本網站；公開版不回報。</li>
<li>無法連網的電腦，可把 <span class="mono">reports</span> 內的 <span class="mono">.json</span> 帶到可連網的電腦，在單位頁上傳。</li>
</ol>
<h2>指令參數</h2>
<table>
<tr><th>參數</th><th>用途</th></tr>
<tr><td class="mono">--offline</td><td>不回報，只產生報告</td></tr>
<tr><td class="mono">--pack TWGCB-01-010</td><td>只檢測指定基準（可重複）</td></tr>
<tr><td class="mono">--out 資料夾</td><td>報告輸出位置</td></tr>
<tr><td class="mono">--no-pause</td><td>結束時不等待按鍵（排程使用）</td></tr>
</table>`;
}

const SECTIONS = ["說明文件", "部署資源", "終止支援"];

export function docsPage() {
  const groups = new Map<string, typeof DOCS.items>();
  for (const item of DOCS.items) {
    const key = `${item.section}|${item.group}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(item);
  }
  return html`<h1>文件中心</h1>
<div class="row">
<input type="search" id="q" placeholder="搜尋名稱或 TWGCB-ID" style="min-width:280px">
<span class="mute small">來源：<a href="${DOCS.source}" rel="noopener" target="_blank">國家資通安全研究院 GCB 專區</a>，${DOCS.checked} 核對</span>
</div>
${SECTIONS.map(
  (section) => html`<section data-sec>
<h2>${section}</h2>
<table>
<tr><th style="width:150px">TWGCB-ID</th><th>名稱</th><th style="width:70px">版本</th><th style="width:110px">發布日期</th><th style="width:190px">下載</th></tr>
${[...groups.entries()]
  .filter(([k]) => k.startsWith(section + "|"))
  .map(([k, items]) => html`<tr data-group><td colspan="5" class="mute small" style="background:#f3f6f7">${k.split("|")[1]}</td></tr>
${items.map(
  (d) => html`<tr data-q="${(d.codes.join(" ") + " " + d.title).toLowerCase()}">
<td class="mono pre nw">${d.codes.join("\n") || "—"}</td><td>${d.title}</td><td>${d.version}</td><td class="nw">${d.date}</td>
<td>${d.files.map(
    (f) => html`<a class="btn small ghost" href="${docUrl(f)}" rel="noopener" title="SHA256 ${f.sha256}">${f.type.toUpperCase()}</a> `,
  )}</td></tr>`,
)}`)}
</table></section>`,
)}
<script>
const q=document.getElementById('q');
q.addEventListener('input',()=>{const v=q.value.trim().toLowerCase();
document.querySelectorAll('tr[data-q]').forEach(r=>{r.hidden=v&&!r.dataset.q.includes(v)});
document.querySelectorAll('tr[data-group]').forEach(g=>{let n=g.nextElementSibling,any=false;while(n&&n.dataset.q!==undefined){if(!n.hidden)any=true;n=n.nextElementSibling}g.hidden=!any});
document.querySelectorAll('section[data-sec]').forEach(s=>{s.hidden=!s.querySelector('tr[data-q]:not([hidden])')});});
</script>`;
}
