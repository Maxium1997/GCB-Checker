# GCB-Checker

依國家資通安全研究院公布的政府組態基準（TWGCB）檢測 Windows 電腦與瀏覽器設定。
不需登入即可離線使用；可連網且有單位回報金鑰時，結果會回報到 https://twgcb.dotwebsite.cc 。

| 基準 | 說明文件 | GPO | 規則數 |
|---|---|---|---|
| TWGCB-01-010 Microsoft Windows 11 | v1.1（1141105） | v1.2 | 431 |
| TWGCB-01-005 Microsoft Windows 10 | v1.4（1101220） | v1.3 | 381 |
| TWGCB-02-003 Google Chrome | v1.8（1150328） | v1.4 | 33 |
| TWGCB-02-006 Microsoft Edge | v1.1（1131213） | v1.1 | 75 |

## 使用方式

1. 下載 `GCBChecker` 資料夾（`GCBChecker.exe` 與 `rules\*.json`）。
2. 執行 `GCBChecker.exe`，同意系統管理員權限提示。
3. 程式自動判斷本機適用的基準（Windows 10／11、已安裝的 Chrome、Edge），在 `reports` 資料夾產生：
   - `Report_TWGCB-01-010 Microsoft Windows 11_電腦名稱.html`：可直接開啟檢視，含全部檢查規則數量、符合、不符合、異常數量
   - 同名 `.csv`：可用 Excel 開啟
   - 同名 `.json`：上傳用

檢測結果：

| 結果 | 意義 |
|---|---|
| 符合 | 目前設定達到 GCB 設定值 |
| 不符合 | 未設定或設定值不符 |
| 異常 | 無法讀取或判定（例如未以系統管理員執行） |
| 不適用 | 只適用舊版瀏覽器的項目 |

常用參數：

```
GCBChecker.exe --offline              只產生離線報告，不回報
GCBChecker.exe --pack TWGCB-02-003    只檢測指定基準
GCBChecker.exe --out D:\gcb           指定報告資料夾
GCBChecker.exe --rules D:\rules       使用其他規則資料夾
```

連線回報設定放在 EXE 旁的 `config.json`（由網站下載時產生）：

```json
{ "server": "https://twgcb.dotwebsite.cc", "unit_key": "單位回報金鑰", "unit_name": "單位名稱" }
```

## 規則包怎麼來

`rules/packs/*.json` 由 `rules/tools` 從官方檔案產生，不手動撰寫：

- **說明文件（.docx）**：TWGCB-ID、類別、名稱、說明、GCB 設定值文字
- **GPO 備份（.zip）**：實際期望值（registry.pol、GptTmpl.inf、audit.csv）
- **政策範本（ADMX／ADML 繁中）**：把「系統管理範本」路徑與名稱對應到登錄位置。使用微軟 Windows 11 ADMX，加上資安院的 GCB 政策範本檔（Windows 11、Chrome、Edge）

「X 以上／以下，但須大於 0」等文字會轉成範圍比對，界線取自 GPO 的值。重新命名帳戶類項目判定「不得為預設名稱」。

重新產生：

```
pip install -r requirements-dev.txt
# 依 rules/sources.json 下載官方檔案到 downloads/（會核對 SHA256），
# 並解開微軟 ADMX 安裝檔取得 PolicyDefinitions 資料夾
cd rules/tools
python -m gcbrules --downloads ../../downloads --admx "<PolicyDefinitions>" --report
```

## 網站（web/）

Cloudflare Worker（TypeScript＋Hono），部署為 `twgcbtool`、網址 https://twgcb.dotwebsite.cc 。

| 路徑 | 內容 | 登入 |
|---|---|---|
| `/` | 首頁、支援的基準與規則數 | 免 |
| `/download` | 公開版檢測程式（不回報） | 免 |
| `/docs` | 文件中心：資安院說明文件、部署資源、終止支援（連到資安院原檔，附 SHA256） | 免 |
| `POST /api/v1/reports` | 檢測程式回報，`Authorization: Bearer <單位回報金鑰>` | 金鑰 |
| `/manage/...` | 單位、電腦、檢測結果、比較、CSV 匯出、成員、換發金鑰、單位版檢測程式下載 | Cloudflare Access |

- 資料庫 D1 `twgcb-db`（`web/migrations`），檢測紀錄保存 30 天，每日 02:00（台北）自動清除。
- 檢測程式來源：main 建置成功後，GitHub Actions 發布到 Release `agent-latest`，網站每小時同步到 R2（`/manage/agent` 可立即同步，也可網頁上傳）。下載單位版時在 ZIP 內加入含單位回報金鑰的 `config.json`。
- 無法連網的電腦：把 `reports` 內的 `.json` 在單位頁上傳匯入。
- 回報金鑰為 `HMAC(REPORT_KEY_SECRET, 單位代號.版本)`，不存資料庫；換發金鑰即讓舊版失效。
- 文件中心清單在 `web/src/data/documents.json`；規則名稱由 `npm run rules` 從 `rules/packs` 產生。

```
cd web
npm ci
npm test                   # Workers 執行環境內的整合測試（D1、R2 皆為本機模擬）
npx wrangler d1 migrations apply twgcb-db --local
npm run dev                # .dev.vars 設 DEV_USER、SUPER_ADMINS、REPORT_KEY_SECRET 可略過 Access 登入
```

上線：Cloudflare Workers Builds 連結本專案（根目錄 `web`、建置指令 `npm run rules`），推到 main 即部署。
D1 `twgcb-db` 與 Access 應用程式（`twgcb.dotwebsite.cc/manage`）已建立；`REPORT_KEY_SECRET`、`SUPER_ADMINS` 以 Worker secret 設定。

## 開發

```
pip install -r requirements-dev.txt
python -m pytest            # 單元測試，含「依規則合成的合規電腦應全部符合」
pyinstaller GCBChecker.spec # 產生 dist/GCBChecker.exe
```

GitHub Actions 會在 Windows 上跑測試、建置 EXE、實際執行一次檢測，並提供 `GCBChecker` 下載檔。

```
agent/        代理程式（Python）
  gcbchecker/   collectors（登錄檔、secedit、auditpol）、engine、report、upload、cli
rules/
  packs/        規則包
  tools/        規則產生工具
  sources.json  官方檔案清單與 SHA256
```
