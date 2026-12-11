import { SCOPES, type Scope } from "./catalog";

/**
 * 給 `irm <網站>/run.ps1 | iex` 使用的 PowerShell 腳本。
 * 由 PowerShell 下載的檔案不會被標記為「來自網際網路」，所以解壓後的 EXE 不會被 SmartScreen 擋下。
 * 需相容 Windows PowerShell 5.1。
 */
export function runScript(origin: string, scope: Scope): string {
  const url = `${origin}/download/${SCOPES[scope].file}`;
  return `# TWGCB 檢測程式：下載最新版並執行
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$dest = Join-Path ([Environment]::GetFolderPath('Desktop')) 'GCBChecker'
$zip = Join-Path $env:TEMP 'GCBChecker-download.zip'
Write-Host '下載檢測程式…'
Invoke-WebRequest -UseBasicParsing -Uri '${url}' -OutFile $zip
# 移除上次留下的設定檔，避免沿用其他檢查範圍；reports 資料夾保留
if (Test-Path $dest) { Get-ChildItem -Path $dest -Recurse -Filter 'config.json' | Remove-Item -Force }
Expand-Archive -Path $zip -DestinationPath $dest -Force
Remove-Item $zip -Force
$exe = Get-ChildItem -Path $dest -Recurse -Filter 'GCBChecker.exe' | Select-Object -First 1
if (-not $exe) { throw '找不到 GCBChecker.exe' }
Write-Host ('已放在 ' + $exe.DirectoryName + '，報告會存在旁邊的 reports 資料夾。')
Start-Process -FilePath $exe.FullName -WorkingDirectory $exe.DirectoryName -Verb RunAs
`;
}
