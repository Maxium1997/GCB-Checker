import { SCOPES, type Scope } from "./catalog";

/** 對外網址；正式環境一律用 https（下載不能走明文）。 */
export function publicOrigin(requestUrl: string): string {
  const u = new URL(requestUrl);
  return u.hostname === "localhost" || u.hostname === "127.0.0.1" ? u.origin : `https://${u.host}`;
}

/**
 * 給 `irm <網站>/run.ps1 | iex` 使用的 PowerShell 腳本。
 * 由 PowerShell 下載的檔案不會被標記為「來自網際網路」，所以解壓後的 EXE 不會被 SmartScreen 擋下。
 * 需相容 Windows PowerShell 5.1。
 */
export function runScript(origin: string, scope: Scope, exeSha256?: string): string {
  const url = `${origin}/download/${SCOPES[scope].file}`;
  return `# TWGCB 檢測程式：下載最新版並執行
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$dest = Join-Path ([Environment]::GetFolderPath('Desktop')) 'GCBChecker'
$zip = Join-Path $env:TEMP 'GCBChecker-download.zip'
Write-Host '下載檢測程式…'
Invoke-WebRequest -UseBasicParsing -Uri '${url}' -OutFile $zip
# 清掉上次的程式、規則與設定，只保留各 reports 資料夾（在 EXE 旁，可能在下一層），避免載入舊的或多出來的規則檔
if (Test-Path $dest) { Get-ChildItem -Path $dest -Recurse -Force -File | Where-Object { $_.FullName.Substring($dest.Length) -notmatch '[\\\\/]reports(_[^\\\\/]+)?[\\\\/]' } | Remove-Item -Force }
Expand-Archive -Path $zip -DestinationPath $dest -Force
Remove-Item $zip -Force
$exe = Get-ChildItem -Path $dest -Recurse -Filter 'GCBChecker.exe' | Select-Object -First 1
if (-not $exe) { throw '找不到 GCBChecker.exe' }
${exeSha256 && /^[0-9a-f]{64}$/.test(exeSha256) ? `# 核對網站公布的 SHA-256，不符就不執行
if ((Get-FileHash -Algorithm SHA256 -Path $exe.FullName).Hash.ToLower() -ne '${exeSha256}') { Remove-Item $exe.FullName -Force; throw 'GCBChecker.exe 的 SHA-256 與網站公布的不符，已停止執行' }
Write-Host 'SHA-256 核對正確。'
` : ""}Write-Host ('已放在 ' + $exe.DirectoryName + '，報告會依類別存在旁邊的 reports_OS、reports_Chrome、reports_Edge 資料夾。')
Start-Process -FilePath $exe.FullName -WorkingDirectory $exe.DirectoryName -Verb RunAs
`;
}

/** 啟動檔檔名，例如 GCBChecker-Chrome.cmd */
export function launcherName(scope: Scope): string {
  return SCOPES[scope].file.replace(/\.zip$/, ".cmd");
}

/**
 * 點兩下即可執行的啟動檔：呼叫 PowerShell 下載並執行 run.ps1。
 * 只用 ASCII，避免 cmd 的字碼頁造成亂碼；行尾用 CRLF。
 */
export function launcherCmd(origin: string, scope: Scope): string {
  const url = `${origin}/run.ps1?scope=${scope}`;
  return [
    "@echo off",
    "rem TWGCB GCBChecker launcher",
    `powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "irm '${url}' | iex"`,
    "if errorlevel 1 pause",
    "",
  ].join("\r\n");
}
