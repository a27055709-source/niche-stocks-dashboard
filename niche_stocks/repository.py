"""本地 JSON 資料庫讀寫、自動備份、安全合併（upsert）與 CSV 匯出模組。"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from niche_stocks.models import StockRecord, normalize_record, normalize_tags, today_str

# 專案根目錄與預設資料路徑
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
STOCKS_FILE = DATA_DIR / "stocks.json"
BACKUP_DIR = DATA_DIR / "backups"


class StockRepositoryError(Exception):
    """讀寫股票資料庫失敗時拋出之例外。"""


def ensure_data_dirs(stocks_path: Path = STOCKS_FILE, backup_dir: Path = BACKUP_DIR) -> None:
    """確保資料與備份目錄存在。"""
    stocks_path.parent.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)


def create_backup(
    stocks_path: Path = STOCKS_FILE,
    backup_dir: Path = BACKUP_DIR,
    reason: str = "update",
) -> Path | None:
    """在寫入前建立時間戳備份檔，避免誤改或遺失研究資料。"""
    if not stocks_path.exists():
        return None
    ensure_data_dirs(stocks_path, backup_dir)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:18]
    safe_reason = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in reason)
    target = backup_dir / f"stocks_{stamp}_{safe_reason}.json"
    shutil.copy2(stocks_path, target)
    return target


def list_backups(backup_dir: Path = BACKUP_DIR) -> list[dict[str, Any]]:
    """列出既有備份檔案（依建立時間由新到舊排序）。"""
    if not backup_dir.exists():
        return []
    files = sorted(backup_dir.glob("stocks_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    items: list[dict[str, Any]] = []
    for path in files:
        stat = path.stat()
        items.append(
            {
                "檔名": path.name,
                "建立時間": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "檔案大小 (KB)": round(stat.st_size / 1024, 1),
                "路徑": str(path),
            }
        )
    return items


def load_database(stocks_path: Path = STOCKS_FILE) -> dict[str, Any]:
    """讀取完整 JSON 資料庫內容。"""
    ensure_data_dirs(stocks_path)
    if not stocks_path.exists():
        return {"schema_version": 1, "updated_at": today_str(), "stocks": []}
    try:
        raw = json.loads(stocks_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StockRepositoryError(f"JSON 格式錯誤，無法讀取 {stocks_path.name}：{exc}") from exc

    stocks_raw = raw.get("stocks", [])
    if not isinstance(stocks_raw, list):
        raise StockRepositoryError("資料庫格式異常：`stocks` 欄位必須為陣列。")

    records = [normalize_record(item) for item in stocks_raw if isinstance(item, dict)]
    return {
        "schema_version": int(raw.get("schema_version", 1)),
        "updated_at": str(raw.get("updated_at") or today_str()),
        "stocks": records,
    }


def load_stocks(stocks_path: Path = STOCKS_FILE) -> list[StockRecord]:
    """讀取所有股票研究紀錄清單。"""
    return load_database(stocks_path)["stocks"]


def save_stocks(
    records: list[StockRecord],
    stocks_path: Path = STOCKS_FILE,
    backup_dir: Path = BACKUP_DIR,
    reason: str = "save",
) -> Path | None:
    """安全寫入股票清單至本地 JSON（寫入前自動備份，並採暫存檔原子替換）。"""
    ensure_data_dirs(stocks_path, backup_dir)
    backup_path = create_backup(stocks_path, backup_dir, reason=reason)

    normalized = [normalize_record(dict(rec)) for rec in records]
    # 依最近提及日期（新到舊）、初次收錄日期（新到舊）、代號（升冪）穩定排序
    normalized.sort(
        key=lambda r: (r["last_mentioned_date"], r["added_date"], r["code"]),
        reverse=True,
    )
    payload = {
        "schema_version": 1,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stocks": normalized,
    }
    tmp_path = stocks_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(stocks_path)
    return backup_path


def update_single_stock(
    code: str,
    updates: dict[str, Any],
    history_note: str | None = None,
    stocks_path: Path = STOCKS_FILE,
    backup_dir: Path = BACKUP_DIR,
) -> StockRecord:
    """更新單檔股票欄位（供儀表板即時編輯狀態、星等、標籤與個人筆記使用）。"""
    target_code = str(code).strip().upper()
    records = load_stocks(stocks_path)
    for idx, rec in enumerate(records):
        if rec["code"] == target_code:
            merged: dict[str, Any] = dict(rec)
            for key, value in updates.items():
                if key == "tags":
                    merged["tags"] = normalize_tags(value)
                elif key in merged and key != "code":
                    merged[key] = value
            if history_note and history_note.strip():
                history = list(merged.get("update_history", []))
                history.append({"date": today_str(), "note": history_note.strip()})
                merged["update_history"] = history
            normalized = normalize_record(merged)
            records[idx] = normalized
            save_stocks(records, stocks_path, backup_dir, reason=f"edit_{target_code}")
            return normalized
    raise StockRepositoryError(f"找不到股票代號 {target_code}，無法更新。")


def upsert_stocks(
    incoming_items: list[dict[str, Any]],
    *,
    mention_date: str | None = None,
    stocks_path: Path = STOCKS_FILE,
    backup_dir: Path = BACKUP_DIR,
) -> dict[str, list[str]]:
    """依使用者指定規則合併每日新清單：

    - 新股票：直接新增建檔。
    - 已收錄股票：保留原本研究資料與個人筆記，更新「最近提及日期」與提及次數，
      合併新題材標籤，並將新補充動態追加至 `update_history`。
    """
    ref_date = mention_date or today_str()
    records = load_stocks(stocks_path)
    index_by_code = {rec["code"]: idx for idx, rec in enumerate(records)}

    added_codes: list[str] = []
    updated_codes: list[str] = []

    for raw in incoming_items:
        code = str(raw.get("code", "")).strip().upper()
        if not code:
            continue

        if code not in index_by_code:
            new_raw = dict(raw)
            new_raw.setdefault("added_date", ref_date)
            new_raw.setdefault("last_mentioned_date", ref_date)
            new_raw.setdefault("mention_count", 1)
            new_raw.setdefault("is_demo", False)
            if not new_raw.get("update_history"):
                init_note = str(raw.get("update_note") or "初次建檔收錄").strip()
                new_raw["update_history"] = [{"date": ref_date, "note": init_note}]
            records.append(normalize_record(new_raw))
            index_by_code[code] = len(records) - 1
            added_codes.append(f"{code} {new_raw.get('name', '')}".strip())
        else:
            existing = dict(records[index_by_code[code]])
            # 保留原有核心欄位與個人筆記；僅在原欄位為空時補齊
            for field in (
                "name",
                "market",
                "sector",
                "sub_sector",
                "industry_position",
                "products",
                "competitive_advantage",
                "summary",
                "supply_chain_role",
            ):
                if not str(existing.get(field, "")).strip() and str(raw.get(field, "")).strip():
                    existing[field] = str(raw[field]).strip()

            # 合併新題材標籤（不覆蓋原本標籤）
            merged_tags = normalize_tags(list(existing.get("tags", [])) + normalize_tags(raw.get("tags")))
            existing["tags"] = merged_tags

            # 更新最近提及日期與累計次數
            existing["last_mentioned_date"] = max(str(existing.get("last_mentioned_date", "")), ref_date)
            existing["mention_count"] = int(existing.get("mention_count", 1)) + 1

            # 若來料有補充最新動態，追加至更新歷程
            update_note = str(raw.get("update_note", "")).strip()
            if not update_note:
                update_note = "再次納入研究清單，保留既有筆記並更新最近提及日期"
            history = list(existing.get("update_history", []))
            history.append({"date": ref_date, "note": update_note})
            existing["update_history"] = history

            records[index_by_code[code]] = normalize_record(existing)
            updated_codes.append(f"{code} {existing['name']}".strip())

    save_stocks(records, stocks_path, backup_dir, reason="upsert")
    return {"added": added_codes, "updated": updated_codes}


def stocks_to_dataframe(records: list[StockRecord]) -> pd.DataFrame:
    """將股票清單轉為結構化 pandas DataFrame，便於篩選、展示與匯出。"""
    if not records:
        return pd.DataFrame(
            {
                "code": pd.Series(dtype="string"),
                "name": pd.Series(dtype="string"),
                "market": pd.Series(dtype="string"),
                "sector": pd.Series(dtype="string"),
                "sub_sector": pd.Series(dtype="string"),
                "industry_position": pd.Series(dtype="string"),
                "products": pd.Series(dtype="string"),
                "competitive_advantage": pd.Series(dtype="string"),
                "summary": pd.Series(dtype="string"),
                "supply_chain_role": pd.Series(dtype="string"),
                "tags": pd.Series(dtype="object"),
                "status": pd.Series(dtype="string"),
                "rating": pd.Series(dtype="int64"),
                "added_date": pd.Series(dtype="string"),
                "last_mentioned_date": pd.Series(dtype="string"),
                "mention_count": pd.Series(dtype="int64"),
                "notes": pd.Series(dtype="string"),
                "is_demo": pd.Series(dtype="bool"),
            }
        )
    df = pd.DataFrame(records)
    return df


def dataframe_to_csv_bytes(records: list[StockRecord]) -> bytes:
    """將股票清單匯出為含 UTF-8 BOM 的 CSV 位元組（Excel 直接開啟中文不亂碼）。"""
    rows: list[dict[str, Any]] = []
    for rec in records:
        rows.append(
            {
                "代號": rec["code"],
                "股名": rec["name"],
                "市場別": rec["market"],
                "產業大分類": rec["sector"],
                "產業細分類": rec["sub_sector"],
                "產業地位": rec["industry_position"],
                "主要競爭力在哪": rec["competitive_advantage"],
                "核心產品": rec["products"],
                "公司簡述": rec["summary"],
                "供應鏈定位": rec["supply_chain_role"],
                "題材標籤": "、".join(rec["tags"]),
                "研究狀態": rec["status"],
                "星等評分": rec["rating"],
                "初次收錄日": rec["added_date"],
                "最近提及日": rec["last_mentioned_date"],
                "提及次數": rec["mention_count"],
                "個人研究備註": rec["notes"],
            }
        )
    export_df = pd.DataFrame(rows)
    return export_df.to_csv(index=False).encode("utf-8-sig")
