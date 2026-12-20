"""
Albion Online 黑市製造利潤計算機 - 本機服務主程式
"""

import os
import sys
import hmac
import time
import mimetypes
import threading
import webbrowser
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends, Header, Query, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from urllib.parse import unquote

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from scanner import MarketScanner
from items_database import calculate_quality_chances, EQUIPMENT_DEFINITIONS, get_item_focus_cost
import ledger_manager
import json

SPECS_FILE = os.path.join("data", "specs.json")

def load_saved_specs() -> Dict[str, Any]:
    """從 data/specs.json 載入使用者專精與食物設定，避免瀏覽器快取清除遺失"""
    if os.path.exists(SPECS_FILE):
        try:
            with open(SPECS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[警告] 讀取專精檔案失敗: {e}")
    return {
        "inner_spec": 100,
        "outer_spec": 100,
        "food_type": "kraken",
        "user_base_capital": 20000000,
        "mammoth_target": 360000000,
        "item_specs": {},
        "mastery_specs": {}
    }

def save_specs_to_file(data: Dict[str, Any]) -> bool:
    """持久化保存使用者專精與食物設定至 data/specs.json"""
    os.makedirs("data", exist_ok=True)
    try:
        with open(SPECS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[錯誤] 儲存專精檔案失敗: {e}")
        return False

scanner = MarketScanner(server_key="east")
# 系統啟動時載入本機已儲存專精數據
_init_specs = load_saved_specs()
scanner.inner_spec = _init_specs.get("inner_spec", 100)
scanner.outer_spec = _init_specs.get("outer_spec", 100)
scanner.item_specs = _init_specs.get("item_specs") or {}
scanner.mastery_specs = _init_specs.get("mastery_specs") or {}
scanner.refining_specs = _init_specs.get("refining_specs") or {}
scanner.food = _init_specs.get("food_type", "kraken")
scanner.custom_rune_prices = _init_specs.get("rune_custom_prices", {"T4": None, "T5": None, "T6": None, "T7": None, "T8": None})
os.makedirs("static", exist_ok=True)


def verify_write_access(
    x_access_token: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
):
    """若伺服器有設定 ACCESS_TOKEN 環境變數，寫入型端點需攜帶相符口令（本機未設定則免密）"""
    expected = os.environ.get("ACCESS_TOKEN", "").strip()
    if not expected:
        return
    provided = (x_access_token or token or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="未授權存取：缺少或無效的 ACCESS_TOKEN")

@asynccontextmanager
async def lifespan(app: FastAPI):
    def background_first_scan():
        if os.environ.get("RENDER") or os.environ.get("PORT"):
            time.sleep(2.0)
        try:
            print("[系統] 正在抓取最新市場行情...")
            scanner.run_full_scan()
            print("[系統] 市場行情已更新完畢。")
        except Exception as e:
            print(f"[警告] 初次背景市場掃描異常: {e}")

    threading.Thread(target=background_first_scan, daemon=True).start()
    yield

app = FastAPI(title="阿爾比恩黑市製造利潤計算機", lifespan=lifespan)


@app.get("/healthz")
def healthz():
    """輕量雲端健康檢查端點（無鎖、零 I/O，確保 Render 喚醒瞬間通過探針）"""
    return {
        "ok": True,
        "scanning": scanner.is_scanning,
        "items": len(scanner.equipment_cache),
    }


@app.middleware("http")
async def add_api_no_cache_headers(request: Request, call_next):
    """避免瀏覽器快取 API 回應或混用新舊 ES Module 導致專精與畫面不同步"""
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    elif path == "/" or path.startswith("/static/js/") or path.startswith("/static/css/"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response

class ConfigRequest(BaseModel):
    server: Optional[str] = None
    rrr_no_focus: Optional[float] = None
    rrr_focus: Optional[float] = None
    tax: Optional[float] = None
    order_fee: Optional[float] = None
    sell_mode: Optional[str] = None
    price_basis: Optional[str] = None
    journal_subsidy: Optional[bool] = None
    journal_mode: Optional[str] = None
    inner_spec: Optional[int] = None
    outer_spec: Optional[int] = None
    food: Optional[str] = None
    safe_batch_pct: Optional[float] = None
    safe_batch_cap: Optional[int] = None
    bubble_threshold: Optional[float] = None
    royal_batch_qty: Optional[int] = None
    custom_rune_prices: Optional[Dict[str, Optional[int]]] = None

class LedgerRequest(BaseModel):
    date: Optional[str] = None
    type: str = "支出"
    tier: str = "T4.0"
    name: str
    quality: str = "一般"
    qty: int = 1
    price: int = 0
    fee: int = 0
    sell_mode: Optional[str] = None
    mode: Optional[str] = None

@app.get("/", response_class=HTMLResponse)
def get_index():
    index_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if not os.path.exists(index_path):
        index_path = os.path.join("static", "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>找不到前端頁面 static/index.html</h1>"

@app.get("/api/status")
def get_status():
    return {
        "server": scanner.server_key,
        "rrr_no_focus": scanner.rrr_no_focus,
        "rrr_focus": scanner.rrr_focus,
        "tax": scanner.tax,
        "order_fee": scanner.order_fee,
        "sell_mode": scanner.sell_mode,
        "journal_subsidy": scanner.journal_subsidy,
        "journal_mode": scanner.journal_mode,
        "inner_spec": scanner.inner_spec,
        "outer_spec": scanner.outer_spec,
        "food": scanner.food,
        "price_basis": scanner.price_basis,
        "safe_batch_pct": scanner.safe_batch_pct,
        "safe_batch_cap": scanner.safe_batch_cap,
        "bubble_threshold": scanner.bubble_threshold,
        "royal_batch_qty": getattr(scanner, "royal_batch_qty", 100),
        "is_scanning": scanner.is_scanning,
        "scan_progress": scanner.scan_progress,
        "last_scan_time": scanner.last_scan_time,
        "total_items": len(scanner.equipment_cache)
    }

@app.post("/api/scan")
def trigger_scan():
    if scanner.is_scanning:
        return {"success": False, "message": "正在更新中，請稍候..."}
    return scanner.run_full_scan()

@app.get("/api/radar")
def get_radar_data():
    if not scanner.equipment_cache:
        scanner.run_full_scan()
        
    return {
        "last_scan_time": scanner.last_scan_time,
        "server": scanner.server_key,
        "rrr_no_focus": scanner.rrr_no_focus,
        "rrr_focus": scanner.rrr_focus,
        "tax": scanner.tax,
        "order_fee": scanner.order_fee,
        "sell_mode": scanner.sell_mode,
        "journal_subsidy": scanner.journal_subsidy,
        "journal_mode": scanner.journal_mode,
        "inner_spec": scanner.inner_spec,
        "outer_spec": scanner.outer_spec,
        "food": scanner.food,
        "safe_batch_pct": scanner.safe_batch_pct,
        "safe_batch_cap": scanner.safe_batch_cap,
        "bubble_threshold": scanner.bubble_threshold,
        "royal_batch_qty": getattr(scanner, "royal_batch_qty", 100),
        "rune_prices": getattr(scanner, "rune_prices_cache", {}),
        "custom_rune_prices": getattr(scanner, "custom_rune_prices", {}),
        "quality_stats": calculate_quality_chances(scanner.inner_spec, scanner.outer_spec, scanner.food, False),
        "materials": scanner.materials_cache,
        "artifacts": scanner.artifacts_cache,
        "enchant_mats": scanner.enchant_mats_cache,
        "refining": scanner.refining_cache,
        "refining_resources": scanner.refining_resources_cache,
        "equipments": scanner.equipment_cache,
        "equipment_definitions": EQUIPMENT_DEFINITIONS
    }

@app.get("/api/config")
def get_config():
    return {
        "server": scanner.server_key,
        "rrr_no_focus": scanner.rrr_no_focus,
        "rrr_focus": scanner.rrr_focus,
        "tax": scanner.tax,
        "order_fee": scanner.order_fee,
        "sell_mode": scanner.sell_mode,
        "journal_subsidy": scanner.journal_subsidy,
        "journal_mode": scanner.journal_mode,
        "inner_spec": scanner.inner_spec,
        "outer_spec": scanner.outer_spec,
        "food": scanner.food,
        "price_basis": scanner.price_basis,
        "safe_batch_pct": scanner.safe_batch_pct,
        "safe_batch_cap": scanner.safe_batch_cap,
        "bubble_threshold": scanner.bubble_threshold,
        "royal_batch_qty": getattr(scanner, "royal_batch_qty", 100),
        "rune_prices": getattr(scanner, "rune_prices_cache", {}),
        "custom_rune_prices": getattr(scanner, "custom_rune_prices", {})
    }

@app.post("/api/config", dependencies=[Depends(verify_write_access)])
def update_config(cfg: ConfigRequest):
    need_rescan = (cfg.server is not None and cfg.server != scanner.server_key) or \
                  (cfg.price_basis is not None and cfg.price_basis != scanner.price_basis)
    
    scanner.set_config(
        server_key=cfg.server,
        rrr_no_focus=cfg.rrr_no_focus,
        rrr_focus=cfg.rrr_focus,
        tax=cfg.tax,
        order_fee=cfg.order_fee,
        sell_mode=cfg.sell_mode,
        price_basis=cfg.price_basis,
        journal_subsidy=cfg.journal_subsidy,
        journal_mode=cfg.journal_mode,
        inner_spec=cfg.inner_spec,
        outer_spec=cfg.outer_spec,
        food=cfg.food,
        safe_batch_pct=cfg.safe_batch_pct,
        safe_batch_cap=cfg.safe_batch_cap,
        bubble_threshold=cfg.bubble_threshold,
        royal_batch_qty=cfg.royal_batch_qty,
        custom_rune_prices=cfg.custom_rune_prices
    )
    
    if need_rescan:
        scanner.run_full_scan()
    elif scanner.materials_cache and scanner.equipment_cache:
        scanner.recalculate_all_equipments()

    return {"success": True, "config": get_config()}

class ManualMaterialPriceRequest(BaseModel):
    mat_type: str
    tier: str
    city_scope: str = "refining"  # "refining" or "caerleon"
    price: int

@app.post("/api/materials/refresh")
def refresh_materials():
    """單獨主動更新跨城材料行情 (極速 ~1-2 秒)，並持久化保存到 data/materials_cache.json"""
    res = scanner.refresh_materials_only()
    return res

@app.post("/api/materials/manual-price", dependencies=[Depends(verify_write_access)])
def set_manual_material_price(req: ManualMaterialPriceRequest):
    """手動覆寫單項原物料價格（解決 AODP 尚未同步或缺價時無法即時試算的問題）"""
    try:
        updated = scanner.update_manual_material_price(
            mat_type=req.mat_type,
            tier=req.tier,
            city_scope=req.city_scope,
            price=req.price,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if updated is None:
        raise HTTPException(status_code=404, detail="找不到對應的材料項目")
    return {
        "success": True,
        "material": updated,
        "materials": scanner.materials_cache,
    }

@app.get("/api/materials")
def get_materials():
    """獲取跨城材料、神器元件與附魔石行情資料與時效狀態"""
    if not scanner.materials_cache:
        scanner.load_materials_cache()
    if not scanner.artifacts_cache:
        scanner.load_artifacts_cache()
    return {
        "success": True,
        "materials": scanner.materials_cache,
        "artifacts": scanner.artifacts_cache,
        "enchant_mats": scanner.enchant_mats_cache,
        "count": len(scanner.materials_cache),
        "artifacts_count": len(scanner.artifacts_cache),
    }


class ManualArtifactPriceRequest(BaseModel):
    api_id: str
    city: str = "Fort Sterling"
    price: int


@app.post("/api/artifacts/refresh")
def refresh_artifacts():
    """獨立快速刷新 420 款神器元件與符文/魂石/遺跡全城行情"""
    return scanner.refresh_artifacts_only()


@app.post("/api/artifacts/manual-price", dependencies=[Depends(verify_write_access)])
def set_manual_artifact_price(req: ManualArtifactPriceRequest):
    """手動覆寫單項神器元件於指定城市的直購價格"""
    try:
        updated = scanner.update_manual_artifact_price(
            api_id=req.api_id,
            city=req.city,
            price=req.price,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if updated is None:
        raise HTTPException(status_code=404, detail="找不到對應的神器元件項目")
    return {
        "success": True,
        "artifact": updated,
        "artifacts": scanner.artifacts_cache,
    }


class ManualRefiningPriceRequest(BaseModel):
    api_id: str
    city: str = "Fort Sterling"
    price: int


@app.get("/api/refining")
def get_refining():
    """獲取 85 條六大城資源精煉套利資料與 95 款原材/T3/石磚跨城報價"""
    if not scanner.refining_cache:
        scanner.recalculate_refining()
    return {
        "success": True,
        "refining": scanner.refining_cache,
        "refining_resources": scanner.refining_resources_cache,
        "count": len(scanner.refining_cache),
    }


@app.post("/api/refining/refresh")
def refresh_refining():
    """獨立極速刷新精煉原材、T3 與石磚之六大主城報價並重算精煉套利表"""
    return scanner.refresh_refining_only()


@app.post("/api/refining/manual-price", dependencies=[Depends(verify_write_access)])
def set_manual_refining_price(req: ManualRefiningPriceRequest):
    """手動覆寫精煉原始資源 / T3 材 / 石磚在指定城市的直購報價"""
    try:
        updated = scanner.update_manual_refining_resource_price(
            api_id=req.api_id,
            city=req.city,
            price=req.price,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if updated is None:
        raise HTTPException(status_code=404, detail="找不到對應的精煉資源項目")
    return {
        "success": True,
        "resource": updated,
        "refining_resources": scanner.refining_resources_cache,
        "refining": scanner.refining_cache,
    }

@app.get("/api/ledger")
def get_ledger():
    return ledger_manager.get_ledger_records()

@app.post("/api/ledger", dependencies=[Depends(verify_write_access)])
def add_ledger(rec: LedgerRequest):
    success = ledger_manager.add_ledger_record(rec.model_dump())
    if not success:
        raise HTTPException(status_code=500, detail="寫入記帳本失敗，請確認檔案未被鎖定")
    return {"success": True, "data": ledger_manager.get_ledger_records()}

@app.delete("/api/ledger/{record_id}", dependencies=[Depends(verify_write_access)])
def delete_ledger(record_id: int):
    success = ledger_manager.delete_ledger_record(record_id)
    if not success:
        raise HTTPException(status_code=500, detail="刪除記錄失敗")
    return {"success": True, "data": ledger_manager.get_ledger_records()}

@app.post("/api/ledger/restore", dependencies=[Depends(verify_write_access)])
def restore_ledger(records: List[Dict[str, Any]]):
    """從客戶端備份全量還原記帳本 (防止 Render 休眠重啟後紀錄丟失)"""
    success = ledger_manager.restore_ledger_records(records)
    if not success:
        raise HTTPException(status_code=500, detail="還原記帳本失敗")
    return {"success": True, "data": ledger_manager.get_ledger_records()}

@app.get("/api/export-excel")
def export_excel():
    try:
        excel_path = ledger_manager.export_ledger_to_excel()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"匯出記帳本失敗: {e}")
    if os.path.exists(excel_path):
        return FileResponse(
            excel_path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename="記帳.xlsx"
        )
    raise HTTPException(status_code=404, detail="記帳本檔案不存在")


class SpecsRequest(BaseModel):
    inner_spec: Optional[int] = 100
    outer_spec: Optional[int] = 100
    food_type: Optional[str] = "kraken"
    item_specs: Optional[Dict[str, int]] = {}
    mastery_specs: Optional[Dict[str, int]] = {}
    refining_specs: Optional[Dict[str, Dict[str, int]]] = {}
    user_base_capital: Optional[int] = None
    mammoth_target: Optional[int] = None
    rune_custom_prices: Optional[Dict[str, Optional[int]]] = {}
    custom_emv_prices: Optional[Dict[str, int]] = {}
    royal_sell_channel: Optional[str] = None
    royal_emv_discount: Optional[float] = None
    royal_emv_tax: Optional[float] = None
    updated_at: Optional[int] = None

@app.get("/api/specs")
def get_specs():
    """取得持久化儲存之專精設定 (data/specs.json)"""
    return load_saved_specs()

@app.post("/api/specs", dependencies=[Depends(verify_write_access)])
def save_specs(req: SpecsRequest):
    """保存使用者專精程度至檔案 (data/specs.json) 以免遺失"""
    data = req.model_dump()
    if data.get("updated_at") is None:
        data["updated_at"] = int(time.time() * 1000)
    success = save_specs_to_file(data)
    if not success:
        raise HTTPException(status_code=500, detail="儲存專精檔案失敗")
    
    if req.inner_spec is not None:
        scanner.inner_spec = req.inner_spec
    if req.outer_spec is not None:
        scanner.outer_spec = req.outer_spec
    if req.item_specs is not None:
        scanner.item_specs = req.item_specs
    if req.mastery_specs is not None:
        scanner.mastery_specs = req.mastery_specs
    if req.refining_specs is not None:
        scanner.refining_specs = req.refining_specs
        scanner.recalculate_refining()
    if req.food_type is not None:
        scanner.food = req.food_type
    if req.rune_custom_prices is not None:
        scanner.custom_rune_prices = req.rune_custom_prices

    if scanner.equipment_cache:
        scanner.recalculate_all_equipments()
        
    return {"success": True, "message": "專精配置已成功儲存至 data/specs.json", "data": data}


class MarketDepthItem(BaseModel):
    api_id: str
    needed_qty: int = 1
    gross_qty: Optional[int] = None
    fallback_price: Optional[int] = 0

class MarketDepthRequest(BaseModel):
    items: List[MarketDepthItem]
    location: Optional[str] = "Caerleon"
    server: Optional[str] = None
    force_refresh: Optional[bool] = False

@app.post("/api/market-depth")
def post_market_depth(req: MarketDepthRequest):
    """查詢原物料市場供貨深度、是否充足與買齊之正確成本 (含訂單簿穿價滑價試算)"""
    server = req.server or scanner.server_key
    loc = unquote(req.location or "Caerleon").strip()
    if req.force_refresh:
        with scanner._cache_lock:
            for item in req.items:
                scanner.orderbook_cache.pop((server, loc, item.api_id), None)
                scanner.orderbook_cache.pop((server, req.location, item.api_id), None)
            
    items_data = [
        {
            "api_id": it.api_id,
            "needed_qty": it.needed_qty,
            "gross_qty": it.gross_qty if it.gross_qty is not None else it.needed_qty,
            "fallback_price": it.fallback_price or 0
        }
        for it in req.items
    ]
    results = scanner.fetch_market_depth(items_data, location=loc, server_key=server)
    return {
        "success": True,
        "location": loc,
        "server": server,
        "depth": results
    }

@app.get("/api/market-depth")
def get_market_depth(items: str, location: str = "Caerleon", server: Optional[str] = None):
    """以 GET 簡易查詢多品項深度"""
    loc = unquote(location).strip()
    item_ids = [x.strip() for x in items.split(",") if x.strip()]
    items_data = [{"api_id": iid, "needed_qty": 1, "gross_qty": 1} for iid in item_ids]
    results = scanner.fetch_market_depth(items_data, location=loc, server_key=server)
    return {"success": True, "location": loc, "depth": results}


mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn
    import socket
    
    port = int(os.environ.get("PORT", 8000))
    is_cloud = bool(os.environ.get("PORT") or os.environ.get("RENDER"))
    
    def get_local_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    local_ip = get_local_ip()

    print("=" * 60)
    print("  ⚔️ 阿爾比恩 黑市製造利潤計算機 ⚔️")
    print(f"  本機網址: http://localhost:{port}")
    if local_ip != "127.0.0.1":
        print(f"  區網其他裝置 (手機/平板/筆電): http://{local_ip}:{port}")
    print("=" * 60)
    
    def open_browser():
        time.sleep(1.2)
        try:
            webbrowser.open(f"http://localhost:{port}")
        except Exception:
            pass
        
    def free_port(p):
        try:
            import subprocess
            out = subprocess.check_output(f'netstat -ano | findstr :{p}', shell=True).decode()
            for line in out.splitlines():
                if 'LISTENING' in line:
                    parts = line.strip().split()
                    pid = parts[-1]
                    if int(pid) != os.getpid():
                        print(f"  [提示] 發現舊程序 (PID: {pid}) 占用 {p} 埠，正在自動清除釋放...")
                        subprocess.call(f'taskkill /F /PID {pid}', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        time.sleep(0.5)
        except Exception:
            pass

    if not is_cloud:
        free_port(port)
        threading.Thread(target=open_browser, daemon=True).start()
    try:
        uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
    except OSError as e:
        if '10048' in str(e):
            print(f"\n⚠️ 連接埠 {port} 被占用。黑市雷達已在背景執行中，請直接於瀏覽器輸入: http://localhost:{port}")
        else:
            raise e
