"""
Albion Online 黑市套利雷達 - 記帳本管理器
使用 SQLite (data/ledger.db) 作為主儲存引擎以確保並行安全與穩定 ID，
並支援自動一次性自既有 記帳.xlsx 遷移，以及按需匯出 記帳.xlsx。
"""

import os
import sqlite3
import threading
import openpyxl
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

_LEDGER_LOCK = threading.RLock()


def get_ledger_file_path() -> str:
    """取得記帳 Excel 檔案路徑，優先使用 data/ 目錄，若根目錄存在則沿用"""
    if os.path.exists(os.path.join("data", "記帳.xlsx")):
        return os.path.join("data", "記帳.xlsx")
    if os.path.exists("記帳.xlsx"):
        return "記帳.xlsx"
    os.makedirs("data", exist_ok=True)
    return os.path.join("data", "記帳.xlsx")


def get_db_file_path() -> str:
    """取得 SQLite 記帳資料庫路徑（與記帳 Excel 同目錄下的 ledger.db）"""
    xlsx_path = get_ledger_file_path()
    parent_dir = os.path.dirname(xlsx_path) or "data"
    os.makedirs(parent_dir, exist_ok=True)
    return os.path.join(parent_dir, "ledger.db")


LEDGER_FILE = get_ledger_file_path()
LEDGER_DB_FILE = get_db_file_path()
COLUMNS = ["日期", "收支類型", "階級", "項目名稱", "品質", "數量", "單價", "稅費", "總計", "銷售方式"]


def _connect_db(db_path: Optional[str] = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or get_db_file_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _normalize_record_fields(data: Dict[str, Any]) -> Tuple[str, str, str, str, str, int, int, int, int, str]:
    """正規化單筆記帳欄位，確保收支類型、銷售方式與總計算法與歷史 Excel 完全一致"""
    raw_date = str(data.get("date") or datetime.now().strftime("%Y-%m-%d")).strip()
    date_str = raw_date.split(" ")[0] if raw_date else datetime.now().strftime("%Y-%m-%d")
    rec_type = str(data.get("type") or "支出").strip() or "支出"
    tier = str(data.get("tier") or "T4.0").strip()
    name = str(data.get("name") or "").strip()
    quality = str(data.get("quality") or "一般").strip() or "一般"

    try:
        qty = int(float(data.get("qty", 1)))
    except (ValueError, TypeError):
        qty = 1
    try:
        price = int(float(data.get("price", 0)))
    except (ValueError, TypeError):
        price = 0
    try:
        fee = int(float(data.get("fee", 0)))
    except (ValueError, TypeError):
        fee = 0

    raw_mode = str(data.get("sell_mode") or data.get("mode") or "").strip()
    if "支出" in rec_type:
        sell_mode = "-"
    elif raw_mode in ["order", "掛單", "掛單賣出"]:
        sell_mode = "掛單賣出"
    elif raw_mode in ["instant", "直接", "直接賣出"]:
        sell_mode = "直接賣出"
    elif raw_mode in ["none", "custom", "免稅"]:
        sell_mode = "免稅"
    elif raw_mode:
        sell_mode = raw_mode
    else:
        if fee == 0:
            sell_mode = "免稅"
        elif (qty * price) > 0 and (fee / (qty * price)) >= 0.05:
            sell_mode = "掛單賣出"
        else:
            sell_mode = "直接賣出"

    if data.get("total") is not None:
        try:
            total = int(float(data["total"]))
        except (ValueError, TypeError):
            total = (qty * price + fee) if "支出" in rec_type else (qty * price - fee)
    else:
        total = (qty * price + fee) if "支出" in rec_type else (qty * price - fee)

    return (date_str, rec_type, tier, name, quality, qty, price, fee, total, sell_mode)


def _read_legacy_excel_rows(xlsx_path: str) -> List[Tuple[str, str, str, str, str, int, int, int, int, str]]:
    """從既有 記帳.xlsx 讀取資料行並轉為正規化 tuple 清單"""
    rows_out: List[Tuple[str, str, str, str, str, int, int, int, int, str]] = []
    if not os.path.exists(xlsx_path):
        return rows_out
    try:
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
        ws = wb.active
        raw_rows = list(ws.iter_rows(values_only=True))
        if len(raw_rows) <= 1:
            return rows_out
        for r in raw_rows[1:]:
            if not any(r):
                continue
            row_dict = {
                "date": str(r[0]) if len(r) > 0 and r[0] is not None else "",
                "type": str(r[1]) if len(r) > 1 and r[1] is not None else "支出",
                "tier": str(r[2]) if len(r) > 2 and r[2] is not None else "",
                "name": str(r[3]) if len(r) > 3 and r[3] is not None else "",
                "quality": str(r[4]) if len(r) > 4 and r[4] is not None else "一般",
                "qty": r[5] if len(r) > 5 and r[5] is not None else 1,
                "price": r[6] if len(r) > 6 and r[6] is not None else 0,
                "fee": r[7] if len(r) > 7 and r[7] is not None else 0,
                "total": r[8] if len(r) > 8 and r[8] is not None else None,
                "mode": str(r[9]).strip() if len(r) > 9 and r[9] is not None else "",
            }
            rows_out.append(_normalize_record_fields(row_dict))
    except Exception as e:
        print(f"Error reading legacy Excel ledger during migration: {e}")
    return rows_out


def init_ledger_file():
    """初始化 SQLite 記帳資料庫，並在首次啟用時自動自既有 記帳.xlsx 一次性遷移"""
    with _LEDGER_LOCK:
        global LEDGER_FILE, LEDGER_DB_FILE
        LEDGER_FILE = get_ledger_file_path()
        LEDGER_DB_FILE = get_db_file_path()
        conn = _connect_db(LEDGER_DB_FILE)
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ledger_records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        date TEXT NOT NULL,
                        type TEXT NOT NULL,
                        tier TEXT NOT NULL,
                        name TEXT NOT NULL,
                        quality TEXT NOT NULL,
                        qty INTEGER NOT NULL,
                        price INTEGER NOT NULL,
                        fee INTEGER NOT NULL,
                        total INTEGER NOT NULL,
                        mode TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ledger_meta (
                        key TEXT PRIMARY KEY,
                        value TEXT
                    )
                    """
                )
                row = conn.execute(
                    "SELECT value FROM ledger_meta WHERE key = 'migrated_from_xlsx'"
                ).fetchone()
                if not row or row["value"] != "1":
                    cnt = conn.execute("SELECT COUNT(*) AS cnt FROM ledger_records").fetchone()["cnt"]
                    if cnt == 0 and os.path.exists(LEDGER_FILE):
                        legacy_rows = _read_legacy_excel_rows(LEDGER_FILE)
                        if legacy_rows:
                            conn.executemany(
                                """
                                INSERT INTO ledger_records
                                    (date, type, tier, name, quality, qty, price, fee, total, mode)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                legacy_rows,
                            )
                    conn.execute(
                        "INSERT OR REPLACE INTO ledger_meta (key, value) VALUES ('migrated_from_xlsx', '1')"
                    )
        finally:
            conn.close()


def get_ledger_records() -> Dict[str, Any]:
    """讀取記帳本並回傳所有記錄及收支統計"""
    with _LEDGER_LOCK:
        init_ledger_file()
        records: List[Dict[str, Any]] = []
        total_income = 0
        total_expense = 0

        try:
            conn = _connect_db(LEDGER_DB_FILE)
            try:
                rows = conn.execute(
                    "SELECT id, date, type, tier, name, quality, qty, price, fee, total, mode "
                    "FROM ledger_records ORDER BY id ASC"
                ).fetchall()
            finally:
                conn.close()

            for r in rows:
                total = int(r["total"])
                rec_type = r["type"]
                if "收入" in rec_type:
                    total_income += total
                else:
                    total_expense += total

                records.append({
                    "id": int(r["id"]),
                    "date": str(r["date"]).split(" ")[0],
                    "type": rec_type,
                    "tier": r["tier"],
                    "name": r["name"],
                    "quality": r["quality"],
                    "qty": int(r["qty"]),
                    "price": int(r["price"]),
                    "fee": int(r["fee"]),
                    "total": total,
                    "mode": r["mode"],
                })
        except Exception as e:
            print(f"Error reading ledger: {e}")

        net_profit = total_income - total_expense
        return {
            "records": records,
            "total_income": total_income,
            "total_expense": total_expense,
            "net_profit": net_profit,
        }


def add_ledger_record(data: Dict[str, Any]) -> bool:
    """新增一筆紀錄並寫入 SQLite"""
    with _LEDGER_LOCK:
        init_ledger_file()
        try:
            normalized = _normalize_record_fields(data)
            conn = _connect_db(LEDGER_DB_FILE)
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO ledger_records
                            (date, type, tier, name, quality, qty, price, fee, total, mode)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        normalized,
                    )
            finally:
                conn.close()
            return True
        except Exception as e:
            print(f"Error adding record: {e}")
            return False


def delete_ledger_record(record_id: int) -> bool:
    """依穩定主鍵 ID 刪除指定紀錄"""
    with _LEDGER_LOCK:
        init_ledger_file()
        try:
            rid = int(record_id)
            if rid < 1:
                return False
            conn = _connect_db(LEDGER_DB_FILE)
            try:
                with conn:
                    cur = conn.execute("DELETE FROM ledger_records WHERE id = ?", (rid,))
                    return cur.rowcount > 0
            finally:
                conn.close()
        except Exception as e:
            print(f"Error deleting record: {e}")
            return False


def restore_ledger_records(records: List[Dict[str, Any]]) -> bool:
    """以客戶端備份之紀錄全量覆寫/還原記帳本 (防止 Render 容器重啟丟失紀錄)"""
    with _LEDGER_LOCK:
        init_ledger_file()
        try:
            normalized_rows = [_normalize_record_fields(item) for item in records]
            conn = _connect_db(LEDGER_DB_FILE)
            try:
                with conn:
                    conn.execute("DELETE FROM ledger_records")
                    if normalized_rows:
                        conn.executemany(
                            """
                            INSERT INTO ledger_records
                                (date, type, tier, name, quality, qty, price, fee, total, mode)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            normalized_rows,
                        )
                    conn.execute(
                        "INSERT OR REPLACE INTO ledger_meta (key, value) VALUES ('migrated_from_xlsx', '1')"
                    )
            finally:
                conn.close()
            return True
        except Exception as e:
            print(f"Error restoring ledger records: {e}")
            return False


def export_ledger_to_excel(output_path: Optional[str] = None) -> str:
    """從 SQLite 匯出最新記帳明細至 Excel (.xlsx) 並回傳檔案路徑"""
    with _LEDGER_LOCK:
        init_ledger_file()
        target_path = output_path or get_ledger_file_path()
        parent_dir = os.path.dirname(target_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)

        data = get_ledger_records()
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "記帳明細"
        ws.append(COLUMNS)
        for rec in data["records"]:
            ws.append([
                rec["date"],
                rec["type"],
                rec["tier"],
                rec["name"],
                rec["quality"],
                rec["qty"],
                rec["price"],
                rec["fee"],
                rec["total"],
                rec["mode"],
            ])
        wb.save(target_path)
        return target_path
