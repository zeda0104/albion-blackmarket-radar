# Graph Report - 阿爾比恩量化帝國 (2026-12-20 阿瓦隆四階神器・碎片查價・精煉專精星盤版)

## 系統全景概覽
- **模組總結**：6 大架構社群（已完成 P1 模組化重構 + 84 款三階神器 + 28 款阿瓦隆神器裝備與 560 款神器元件 + 皇家製造 EMV 折數銷售渠道 + 六大城資源精煉套利 85 條路線 + 雙頁籤裝備/精煉專精星盤 + 全城 7 城查價網 + 左側可收合側邊欄導覽架構）
- **主架構升級**：
  1. 雲端化託管：Render.com (24hr Free Tier) + `/healthz` 輕量探針 + 延遲初次掃描防喚醒卡死 + GitHub 自動 CI/CD 部署。
  2. 皇家城市製造分頁：支援 6 大城市製造加成（24.8% / 47.9%）、原產地原料成本計算，全面擴充至 192 款裝備線（80 無神器 + 84 三階神器 + 28 阿瓦隆神器，T4~T8 共 3,840 件品項，神器 0% RRR）；新增「預估市價幾幾折賣出 (EMV 批發)」銷售渠道與行內手動鎖定 EMV。
  3. 六大城資源精煉套利：`static/js/refining.js` + `pricing_engine.build_refining_entry` + `/api/refining*`，覆蓋木板/皮革/布料/金屬條/石磚共 85 條 T4~T8 精煉路線、500/500 精煉專精 FCE、產地 36.7%/53.9% RRR、跨城拉貨與出貨目標切換、循環批量採購模擬器與一鍵記帳。
  4. 全城查價網 & 左側可收合側邊欄：整合精煉原料（80）、原始採集材/T3/石磚（95）、四階神器元件（560，含阿瓦隆，7 城橫向比價矩陣）與符文/魂石/遺跡/阿瓦隆碎片（20），並於側邊欄預留「藥水煉金」模組入口。
  5. 猛獁之路任務樹：360M 目標進度試算、階段 I~IV 智慧選品、日常作戰 SOP。
  6. 專精持久化：`data/specs.json` 與 JSON 備份完整保存裝備製造（192 款，含神器篩選與 `+15/+30 FCE`）與資源精煉（5 資源 × T4~T8 共 2,500 點，含即時專注預覽）、自訂 EMV 與折數設定。
  7. P1 架構模組化：
     - 前端拆分：`static/index.html`（純模板，鎖定 Vue `3.5.47`）+ `static/css/app.css` + 原生 ES Modules（`static/js/api.js`, `utils.js`, `state.js`, `specs.js`, `ledger.js`, `radar.js`, `royal.js`, `batch.js`, `mammoth.js`, `refining.js`, `main.js`）。
     - 掃描引擎拆分：`aodp_client.py`（動態 URL 長度分批、單趟合併黑市+皇家 EMV、神器/附魔石與阿瓦隆碎片/原材抓取與雲端限流）+ `pricing_engine.py`（純量化計算、0% 返還神器模型與精煉套利引擎）+ `scanner.py`（協調與材料/神器/精煉快取持久化）。
     - 記帳本升級：`ledger_manager.py` 採用 SQLite（`data/ledger.db`）搭配穩定主鍵 ID、執行緒鎖與一次性 `.xlsx` 遷移，保留 `/api/export-excel` 按需匯出 `記帳.xlsx`。

## 核心社群樞紐 (Community Hubs)
1. **前端介面與交互層 (Community 0)**
   - `static/index.html`、`static/css/app.css`、`static/js/*.js` (黑市雷達、皇家製造、資源精煉、猛獁任務、批量採購、全城查價網、記帳本、雙頁籤專精配置)
2. **API 與服務入口層 (Community 1)**
   - `app.py` (FastAPI 路由、Lifespan 背景初次掃描、可選 `ACCESS_TOKEN` 寫入保護、靜態 MIME 註冊、REST 端點)
3. **市場掃描與量化計算引擎 (Community 2)**
   - `aodp_client.py` (AODP 批次查詢與訂單簿快取)、`pricing_engine.py` (純量化公式：7天深度分析、向下相容多重擲骰模型、暴漲/低谷評估、安全批量、皇家加成與滑價演算法、精煉套利引擎)、`scanner.py` (協調與材料/神器/精煉快取持久化)
4. **裝備配方與常數資料庫 (Community 3)**
   - `items_database.py` (192 裝備線 / 3,840 件變體、560 神器元件、20 附魔與阿瓦隆碎片、85 精煉路線、6 大城市加成矩陣、含同系互助專精 FCE 計算)
5. **資料持久化與儲存層 (Community 4)**
   - `ledger_manager.py`、`data/ledger.db` (主儲存，gitignored)、`data/specs.json`、`data/記帳.xlsx` (按需匯出/舊版遷移來源)
6. **雲端部署與維運層 (Community 5)**
   - `render.yaml`、`Dockerfile`、`.dockerignore`、`Procfile`、`[一鍵上傳GITHUB].bat`、`tests/test_core.py`

## 廢棄與冗餘檔案清查摘要
- ❌ **`static/index.html.reconstructed`** (519 KB)：修復暫存檔，已徹底刪除。
- ⚠️ **`cloudflared.exe`** (55 MB) 與 **`[外網遠端連線]啟動雲端通道.bat`**：轉移至 Render 雲端後已冗餘，可安全移除。
- ⚠️ **`archive/`** (145 MB)：舊版 PyInstaller 打包產物，已自 Git 排除。

> 詳細圖文架構圖請參閱：[`docs/專案架構圖譜.md`](../docs/專案架構圖譜.md)
