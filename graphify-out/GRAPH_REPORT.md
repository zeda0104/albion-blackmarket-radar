# Graph Report - 阿爾比恩量化帝國 (2026-12-11 P1 模組化更新版)

## 系統全景概覽
- **模組總結**：6 大架構社群（已完成 P1 模組化重構：原生 ES Modules 前端、AODP 客戶端與純計算引擎分離、SQLite 記帳持久化）
- **主架構升級**：
  1. 雲端化託管：Render.com (24hr Free Tier) + GitHub 自動 CI/CD 部署。
  2. 皇家城市製造分頁：支援 6 大城市製造加成（24.8% / 47.9%）、原產地原料成本計算，全面升級支援 T4~T8 全系列 (1600 件品項)。
  3. 猛獁之路任務樹：360M 目標進度試算、階段 I~IV 智慧選品、日常作戰 SOP。
  4. 專精持久化：`data/specs.json` 自動保存與載入。
  5. P1 架構模組化：
     - 前端拆分：`static/index.html`（純模板，鎖定 Vue `3.5.47`）+ `static/css/app.css` + 原生 ES Modules（`static/js/api.js`, `utils.js`, `state.js`, `specs.js`, `ledger.js`, `radar.js`, `royal.js`, `batch.js`, `mammoth.js`, `main.js`）。
     - 掃描引擎拆分：`aodp_client.py`（HTTP 連線池、重試與訂單簿快取）+ `pricing_engine.py`（純量化計算與評估模型）+ `scanner.py`（薄協調層與材料快取持久化）。
     - 記帳本升級：`ledger_manager.py` 採用 SQLite（`data/ledger.db`）搭配穩定主鍵 ID、執行緒鎖與一次性 `.xlsx` 遷移，保留 `/api/export-excel` 按需匯出 `記帳.xlsx`。

## 核心社群樞紐 (Community Hubs)
1. **前端介面與交互層 (Community 0)**
   - `static/index.html`、`static/css/app.css`、`static/js/*.js` (黑市雷達、皇家製造、猛獁任務、批量採購、跨城行情、記帳本、專精配置)
2. **API 與服務入口層 (Community 1)**
   - `app.py` (FastAPI 路由、Lifespan 背景初次掃描、可選 `ACCESS_TOKEN` 寫入保護、靜態 MIME 註冊、REST 端點)
3. **市場掃描與量化計算引擎 (Community 2)**
   - `aodp_client.py` (AODP 批次查詢與訂單簿快取)、`pricing_engine.py` (純量化公式：7天深度分析、向下相容多重擲骰模型、暴漲/低谷評估、安全批量、皇家加成與滑價演算法)、`scanner.py` (協調與材料快取持久化)
4. **裝備配方與常數資料庫 (Community 3)**
   - `items_database.py` (1600 件裝備配方全集、6 大城市加成矩陣、含同系互助專精 FCE 計算)
5. **資料持久化與儲存層 (Community 4)**
   - `ledger_manager.py`、`data/ledger.db` (主儲存，gitignored)、`data/specs.json`、`data/記帳.xlsx` (按需匯出/舊版遷移來源)
6. **雲端部署與維運層 (Community 5)**
   - `render.yaml`、`Dockerfile`、`.dockerignore`、`Procfile`、`[一鍵上傳GITHUB].bat`、`tests/test_core.py`

## 廢棄與冗餘檔案清查摘要
- ❌ **`static/index.html.reconstructed`** (519 KB)：修復暫存檔，已徹底刪除。
- ⚠️ **`cloudflared.exe`** (55 MB) 與 **`[外網遠端連線]啟動雲端通道.bat`**：轉移至 Render 雲端後已冗餘，可安全移除。
- ⚠️ **`archive/`** (145 MB)：舊版 PyInstaller 打包產物，已自 Git 排除。

> 詳細圖文架構圖請參閱：[`docs/專案架構圖譜.md`](../docs/專案架構圖譜.md)
