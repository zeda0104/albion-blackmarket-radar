# 專案跨會話持久記憶 (MEMORY.md) - 阿爾比恩量化帝國

> **說明**：本檔案為本專案的本機長效記憶（Cross-Session Memory），AI Agent 啟動或執行新任務時應優先以此為準，避免重複詢問已知事實或覆寫既定架構。

---

## 1. 系統架構與服務拓撲

- **服務端 (Backend)**：
  - `app.py`：採用 FastAPI 框架。
  - **部署環境**：支援本機 `[以系統管理員]開網頁連線8000.bat`（Port 8000）與 Render.com (24hr Free Tier) 雲端容器部署。
  - **背景任務**：FastAPI `lifespan` 事件自動啟動初始市場行情背景快取。
- **量化與演算法 (Core Engine)**：
  - `aodp_client.py`：連接 AODP (Albion Online Data Project) API 批次查詢、HTTP 連線池與 429/5xx 自動退避重試、訂單簿 TTL 快取管理。
  - `pricing_engine.py`：純量化計算模組（零網路/檔案 I/O），封裝雙軌利潤診斷、7 天掛單消化與近期低谷模型、向下相容多重擲骰期望價、防卡單安全批量、訂單簿滑價演算法與皇家 6 大城加成公式。
  - `scanner.py`：薄協調層（`MarketScanner`），整合 `AODPClient`、`pricing_engine` 與本地 `data/materials_cache.json` 持久化與手動覆寫鎖定。
- **裝備資料庫 (Constants Database)**：
  - `items_database.py`：包含 164 款裝備線（80 款無神器 + 84 款三階常規神器：符文/魂石/遺跡，覆蓋 T4.0~T8.3 共 3,280 件品項）、420 款 T4~T8 神器元件（0% RRR 返還）、15 款符文/魂石/遺跡附魔石、原料對照與城市加成矩陣。
- **數據持久化 (Data Store)**：
  - `data/specs.json`：使用者自定義專精等級與手續費配置（自動持久化保存）。
  - `ledger_manager.py`、`data/ledger.db`（SQLite 主儲存，首次自動自 `data/記帳.xlsx` 一次性遷移）：歷史交易與記帳本紀錄，並支援 `/api/export-excel` 按需匯出 `記帳.xlsx`。
- **前端交互介面 (Frontend UI)**：
  - `static/index.html`（純 HTML 模板，鎖定 Vue `3.5.47`，左側可收合側邊欄導覽架構）+ `static/css/app.css` + 原生 ES Modules（`static/js/api.js`, `utils.js`, `state.js`, `specs.js`, `ledger.js`, `radar.js`, `royal.js`, `batch.js`, `mammoth.js`, `refining.js`, `main.js`），整合：
    1. 紅城黑市製造雷達 (Black Market Radar，支援無神器/三階神器篩選)
    2. 皇家城市製造分頁 (Royal Crafting，支援「黑市出貨」與「預估市價幾幾折賣出 (EMV 批發)」雙銷售渠道與手動鎖定 EMV)
    3. 六大城資源精煉套利 (Refining Arbitrage：木板/皮革/布料/金屬條/石磚共 85 條 T4~T8 路線、精煉專精 FCE 500/500、產地 36.7%/53.9% RRR + 每日精煉活動加成、循環批量模擬與一鍵記帳)
    4. 全城查價網 (Multi-City Price Checker：80 款精煉原料 + 95 款採集原材/T3/石磚 + 420 款神器元件 7 城比價矩陣 + 15 款附魔石，支援搜尋、手動鎖價與盤口深度)
    5. 分城批量採購單 (Batch Purchasing Splitter，含神器 0% 返還精算)
    6. 猛獁之路任務樹 (Mammoth Road - 360M 進度試算)、記帳本與專精星盤
    7. 側邊欄預留「藥水煉金」模組擴充入口

---

## 2. 業務常數與公式約定 (不容竄改之核心邏輯)

1. **城市製造加成矩陣**：
   - 堡壘城 (Fort Sterling)：鐵礦相關裝備（重甲、錘子、長矛等）。
   - 沼澤城 (Thetford)：木材/法系相關裝備（布甲、法杖、弓等）。
   - 森林城 (Lymhurst)：獸皮/皮甲與獵人系裝備。
   - 沙漠城 (Bridgewatch)：布匹、火法與副手裝備。
   - 高原城 / 藍城 (Martlock)：斧、鐵頭棍、寒冰法杖、板甲長靴、副手（+15% → 24.8% / 47.9%）。
   - 迷霧城 (Brecilien)：背包、披風（+15% → 24.8% / 47.9%）。
   - 紅城 (Caerleon)：戰拳等無皇家城加成對應裝備作為基準對照（無專注 15.2% / 專注 47.9%）。
2. **選品排序與缺料風控約定**：
   - **預設排序**：紅城雷達預設依「安全批量可實現利潤」(`batch_profit_desc`) 排序、皇家分頁預設依 `royal_safe_batch_desc` 排序；「理論每日極限」(日銷量×單件淨利) 與「安全批量可實現利潤」分離標示。
   - **缺料防呆**：任一配方原料無報價或現貨不足 1 件 (`craftable_qty == 0` / `royal_craftable_qty == 0`) 時，追蹤 `missing_materials` / `royal_missing_materials`，安全批量強制歸 `0`，列表排序強制沉底並禁用快捷加入批量按鈕。
3. **稅率與手續費**：
   - 高級會員（Premium）掛單費 2.5% + 售出稅 4% = 6.5%。
   - 非會員掛單費 2.5% + 售出稅 8% = 10.5%。
   - 系統依據使用者的專精配置即時計算製造淨利潤。
3. **符石附魔與採購風控模型**：
   - 符石（`T4_RUNE`, `T5_RUNE`, `T6_RUNE`）在紅城集市流通量極大，**一律只採用「買單 (Buy Order) 掛單收購」模型**，禁止吃賣單訂單簿深度直購，避免嚴重穿價與溢價（鎖定 0% 滑價）。
4. **製造日誌聲望填充與工人公式**：
   - 官方基礎每單位原料製造聲望：T4: 22.5, T5: 90.0, T6: 270.0, T7: 810.0, T8: 2430.0。
   - 官方附魔聲望倍率：.0: 1.0x, .1: 1.5x, .2: 3.0x, .3: 6.0x。
   - 日誌容量：T4: 3600, T5: 7200, T6: 14400, T7: 28800, T8: 57600。
   - **工坊符石附魔路線關鍵機制**：工匠在工坊製造的是「.0 裝備」，僅獲得 .0 基礎聲望（1.0x）；在神器工坊附魔不給聲望。例如 50 雙 T6 鞋子（8皮革）聲望為 50 * 8 * 270 = 108,000 Fame，精確填寫 108,000 / 14,400 = 7.5 本（約 7~8 本）。

---

## 3. 開發與維護禁忌 (Ponytail 規範約束)

- ✅ **開發完成自主同步雲端**：每次完成新功能開發與本地驗證後，必須**主動自主執行 `git commit` 與 `git push`** 同步至 GitHub 觸發 Render 自動部署，嚴禁留置於本地工作區等待使用者催促提醒。
- ❌ **嚴禁重構運作正常的公式**：任何針對 `scanner.py` 或 `items_database.py` 配方、加成、擲骰機率的調整，必須由使用者明確發起，禁止私自調校。
- ❌ **嚴禁上傳巨大二進位檔**：`cloudflared.exe`、`archive/` 打包檔嚴禁推入 Git。
- ❌ **保持極簡與零多餘依賴**：所有功能擴充以原生標準庫或現有 `fastapi`, `openpyxl`, `requests` 為限。
