# GCB-Checker 檢測工具

一個針對 Windows、Chrome、應用程式的 TWGCB (臺灣政府組態基準) 檢測工具，可生成詳細的安全合規報告。

## 功能特性

- ✅ **Windows 檢測**：登錄表、安全政策、服務檢測
- ✅ **Chrome 檢測**：群組原則、擴充功能、安全設定
- ✅ **應用程式檢測**：已安裝軟體、ActiveX、執行中服務
- ✅ **多格式報告**：JSON、HTML 可視化報告
- ✅ **獨立 EXE**：無需依賴，一鍵執行
- 🔜 **伺服器上傳**：支援自動上傳至檢測伺服器

## 快速開始

### 方式 1：使用編譯好的 EXE（推薦）

```bash
# 直接執行（Windows 7/10/11）
GCBChecker.exe

# 執行完畢後產生：
# - report.json (JSON 格式)
# - report.html (HTML 可視化)
# - report.txt (簡單文本)
```

### 方式 2：從源代碼運行

```bash
# 1. 克隆專案
git clone https://github.com/Maxium1997/GCB-Checker.git
cd GCB-Checker

# 2. 安裝依賴
pip install -r requirements.txt

# 3. 執行檢測
python main.py

# 4. 查看報告
# - report.json
# - report.html
```

## 專案結構

```
GCB-Checker/
├── main.py                      # 程式入口
├── requirements.txt             # 依賴清單
├── build.spec                   # PyInstaller 配置
├── config.json                  # 檢測規則配置
│
├── modules/
│   ├── __init__.py
│   ├── windows_checker.py       # Windows 檢測模組
│   ├── chrome_checker.py        # Chrome 檢測模組
│   ├── application_checker.py   # 應用程式檢測模組
│   ├── report_generator.py      # 報告生成模組
│   └── logger.py                # 日誌記錄
│
├── rules/
│   ├── twgcb_windows.json       # Windows 檢測規則
│   ├── twgcb_chrome.json        # Chrome 檢測規則
│   └── twgcb_application.json   # 應用程式檢測規則
│
├── utils/
│   ├── __init__.py
│   ├── registry_helper.py       # 登錄表輔助函數
│   └── config_loader.py         # 配置載入器
│
└── tests/
    ├── __init__.py
    ├── test_windows.py
    └── test_chrome.py
```

## 構建 EXE

```bash
# 安裝 PyInstaller
pip install pyinstaller

# 執行構建
pyinstaller --onefile --name GCBChecker main.py

# EXE 位置: dist/GCBChecker.exe
```

## 日誌輸出

執行過程中會輸出詳細日誌：

```
[2026-07-08 10:30:00] INFO: 開始 GCB 檢測...
[2026-07-08 10:30:01] INFO: Windows 檢測進行中...
[2026-07-08 10:30:02] PASS: 最小密碼長度 = 8
[2026-07-08 10:30:03] FAIL: SSL 設定未啟用
```

## 開發進度

- [x] Phase 1: Windows 檢測 + 報告生成
- [ ] Phase 2: Chrome + 應用程式檢測
- [ ] Phase 3: 伺服器上傳功能
- [ ] Phase 4: GUI 界面

## 授權

MIT License
