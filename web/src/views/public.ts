import { html, raw } from "hono/html";
import { DOCS, PACKS, SCOPES, docUrl, ruleCount, type Scope } from "../catalog";
import { launcherName } from "../runscript";
import { GITHUB_REPO, RELEASE_TAG, type AgentInfo } from "../agent";
import { fmtTime } from "./layout";

/**
 * 在瀏覽器執行：回傳非 Windows 系統的名稱，Windows 回傳空字串。
 * iPadOS 的 Safari 預設以「桌面版網站」送出 Mac 的 UA，要靠觸控點數區分。
 */
export const OS_NAME_JS = `function(nav){
var ua=nav.userAgent||"",p=(nav.userAgentData&&nav.userAgentData.platform)||nav.platform||"";
if(/Windows/i.test(p)||/Windows NT/.test(ua))return "";
if(/iPhone|iPod/.test(ua))return "iOS";
if(/iPad/.test(ua)||(/Mac/i.test(p+ua)&&nav.maxTouchPoints>1))return "iPadOS";
if(/Android/i.test(p+ua))return "Android";
if(/CrOS|Chrome OS/i.test(p+ua))return "ChromeOS";
if(/Mac/i.test(p+ua))return "macOS";
if(/Linux|X11/i.test(p+ua))return "Linux";
return "";
}`;

export function homePage(agentReady: boolean) {
  const packs = Object.values(PACKS);
  return html`<h1>政府組態基準檢測</h1>
<div class="grid">
<a class="card" href="/download"><h3>下載檢測程式</h3><p>Windows 11／10、Chrome、Edge</p></a>
<a class="card" href="/docs"><h3>文件中心</h3><p>資安院正式文件與部署資源</p></a>
<a class="card" href="/manage"><h3>單位管理</h3><p>匯入檢測結果、比較</p></a>
</div>
<h2>檢測項目</h2>
<table class="two">
<tr class="h"><th>TWGCB-ID</th><th>名稱</th><th>說明文件版本</th><th>類別</th><th class="num">規則數</th></tr>
${packs.map(
  (p) => html`<tr><td class="mono nw">${p.code}</td><td class="grow">${p.name}</td><td class="nw">v${p.doc_version}</td><td class="l2">${p.category}</td><td class="num l2 lab" data-l="規則數">${ruleCount(p.code)}</td></tr>`,
)}
</table>
${agentReady ? "" : html`<p class="mute small">檢測程式尚未上架。</p>`}`;
}

export function downloadPage(info: AgentInfo | null, superAdmin = false, origin = "https://twgcb.dotwebsite.cc") {
  const agentReady = !!info;
  return html`<h1>檢測程式</h1>
<div class="notice" id="osnote" hidden>你目前使用的是 <b id="osname"></b>。檢測程式只能在 Windows 10／11 電腦上執行，請在要檢查的 Windows 電腦上下載。<a href="#" id="showdl">仍要下載</a></div>
<div id="dl">
${agentReady
  ? html`<div class="grid">
${(Object.keys(SCOPES) as Scope[]).map((k) => html`<div class="card dlcard"><h3>${k === "all" ? "全部項目" : SCOPES[k].label}</h3><p>${k === "all"
    ? "自動檢查本機適用的所有基準"
    : SCOPES[k].codes.map((c) => PACKS[c].name).join("、")}</p>
<div class="row"><a class="btn small" href="/download/${launcherName(k)}">下載啟動檔</a><a class="small" href="/download/${SCOPES[k].file}">或下載 zip</a></div></div>`)}
</div><p class="mute small">更新：${fmtTime(info!.uploaded)}</p>`
  : html`<p class="mute">檢測程式尚未上架。${superAdmin ? html` <a href="/manage/agent">前往上架</a>` : ""}</p>`}
</div>
<script>
(()=>{const name=(${raw(OS_NAME_JS)})(navigator);
if(!name)return;document.getElementById('osname').textContent=name;document.getElementById('osnote').hidden=false;
const dl=document.getElementById('dl');dl.hidden=true;document.getElementById('showdl').addEventListener('click',e=>{e.preventDefault();dl.hidden=false;e.target.remove();});})();
</script>
${agentReady ? html`<h2>使用方式</h2>
<div class="steps3">
<div class="step"><b>1</b><h3>下載啟動檔</h3><p>選擇上方要檢查的項目，下載 <span class="mono">.cmd</span> 啟動檔，在要檢查的電腦上點兩下。</p></div>
<div class="step"><b>2</b><h3>允許執行</h3><p>出現「Windows 已保護您的電腦」時，按「其他資訊」→「仍要執行」，再確認系統管理員權限。</p></div>
<div class="step"><b>3</b><h3>查看報告</h3><p>程式會偵測 Windows 版本與瀏覽器並開始檢測，報告存在桌面 <span class="mono">GCBChecker\\reports</span> 資料夾。</p></div>
</div>
<h2>核對檔案</h2>
<p>檢測程式只由 GitHub 自動建置：通過安全掃描與測試後才發布。各版本 zip 內的 <span class="mono">GCBChecker.exe</span> 相同，可用下列 SHA-256 核對；啟動檔執行前也會自動核對，不符就停止。</p>
<table class="stack"><tr class="h"><th>檔案</th><th>SHA-256</th></tr>
<tr><td>GCBChecker.exe</td><td class="mono small">${info!.exeSha256 || "下次發布後提供"}</td></tr>
<tr><td>GCBChecker.zip（全部項目）</td><td class="mono small">${info!.sha256 || "—"}</td></tr></table>
<p class="mute small">在 PowerShell 執行 <span class="mono">Get-FileHash .\\GCBChecker.exe</span> 比對，或到 <a href="https://github.com/${GITHUB_REPO}/releases/tag/${RELEASE_TAG}" rel="noopener" target="_blank">GitHub Release</a> 對照。</p>
<h2>報告</h2>
<ul class="plain">
<li>每個檢測項目產生一份 <span class="mono">Report_TWGCB編號 名稱_電腦名稱</span> 的 <span class="mono">.html</span> 與 <span class="mono">.csv</span>。</li>
<li>不適用的項目會說明原因並略過，例如未安裝 Chrome 或為 Windows Server。</li>
<li>檢測程式完全在本機執行，不連網、不回報。</li>
<li>要集中管理時，把 <span class="mono">reports</span> 內的 <span class="mono">.json</span> 交給單位管理者在單位頁匯入。</li>
</ul>
<h2>其他執行方式</h2>
<details class="grp" open><summary><b>PowerShell 指令</b>不需下載任何檔案</summary>
<div class="cmdrow"><code class="mono cmd" id="cmd">irm ${origin}/run.ps1 | iex</code><button type="button" class="btn small ghost" id="copy">複製</button></div>
<p class="mute small">在「開始」按右鍵開啟 PowerShell 或終端機後貼上。只檢查單一項目時，在網址後加 <span class="mono">?scope=os</span>、<span class="mono">?scope=chrome</span> 或 <span class="mono">?scope=edge</span>。</p>
</details>
<details class="grp"><summary><b>zip 檔</b>無法使用 PowerShell 時</summary>
<ol class="steps">
<li>解壓縮前，在 zip 檔按右鍵選「內容」，勾選「解除封鎖」後按確定。</li>
<li>解壓縮後，在 <span class="mono">GCBChecker.exe</span> 按右鍵選「以系統管理員身分執行」。</li>
<li>報告存在程式旁的 <span class="mono">reports</span> 資料夾。</li>
</ol>
</details>
<script>document.getElementById('copy').addEventListener('click',e=>{navigator.clipboard.writeText(document.getElementById('cmd').textContent).then(()=>{e.target.textContent='已複製'})});</script>` : ""}
<h2>指令參數</h2>
<table>
<tr><th>參數</th><th>用途</th></tr>
<tr><td class="mono">--pack TWGCB-01-010</td><td>只檢測指定基準（可重複）</td></tr>
<tr><td class="mono">--out 資料夾</td><td>報告輸出位置</td></tr>
<tr><td class="mono">--all</td><td>不詢問，檢查全部適用項目</td></tr>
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
<input type="search" id="q" class="search" placeholder="搜尋名稱或 TWGCB-ID">
<span class="mute small">來源：<a href="${DOCS.source}" rel="noopener" target="_blank">國家資通安全研究院 GCB 專區</a>，${DOCS.checked} 核對</span>
</div>
${SECTIONS.map(
  (section) => html`<section data-sec>
<h2>${section}</h2>
${[...groups.entries()]
  .filter(([k]) => k.startsWith(section + "|"))
  .map(([k, items]) => html`<details class="grp" data-group open><summary><b>${k.split("|")[1]}</b>${items.length} 份</summary>
<table class="two" style="table-layout:fixed">
<tr class="h"><th style="width:150px">TWGCB-ID</th><th>名稱</th><th style="width:70px">版本</th><th style="width:110px">發布日期</th><th style="width:190px">下載</th></tr>
${items.map(
  (d) => html`<tr data-q="${(d.codes.join(" ") + " " + d.title).toLowerCase()}">
<td class="mono pre nw">${d.codes.join("\n") || "—"}</td><td class="grow">${d.title}</td><td class="nw">${d.version}</td><td class="nw l2">${d.date}</td>
<td class="l2">${d.files.map(
    (f) => html`<a class="btn small ghost" href="${docUrl(f)}" rel="noopener" title="SHA256 ${f.sha256}">${f.type.toUpperCase()}</a> `,
  )}</td></tr>`,
)}
</table></details>`)}
</section>`,
)}
<script>
const q=document.getElementById('q'),groups=document.querySelectorAll('details[data-group]');
const narrow=matchMedia('(max-width:720px)').matches;
if(narrow)groups.forEach(g=>{g.open=false});
q.addEventListener('input',()=>{const v=q.value.trim().toLowerCase();
document.querySelectorAll('tr[data-q]').forEach(r=>{r.hidden=v&&!r.dataset.q.includes(v)});
groups.forEach(g=>{const any=!!g.querySelector('tr[data-q]:not([hidden])');g.hidden=!any;g.open=v?any:!narrow});
document.querySelectorAll('section[data-sec]').forEach(s=>{s.hidden=!s.querySelector('details[data-group]:not([hidden])')});});
</script>`;
}
