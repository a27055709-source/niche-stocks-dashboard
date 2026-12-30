"""資料模型、常數與台股外部連結產生器。"""

from __future__ import annotations

from datetime import date
from typing import Any, TypedDict

# 市場別選項
MARKET_OPTIONS: list[str] = ["上市", "上櫃", "興櫃"]

# 研究狀態選項（順序對應研究漏斗）
STATUS_OPTIONS: list[str] = ["待觀察", "深入研究", "追蹤中", "已剔除"]

# 狀態對應徽章顏色（符合 Streamlit Markdown badge 語法）
STATUS_BADGE_COLORS: dict[str, str] = {
    "待觀察": "blue",
    "深入研究": "orange",
    "追蹤中": "green",
    "已剔除": "gray",
}

# 狀態對應 Material icon
STATUS_ICONS: dict[str, str] = {
    "待觀察": ":material/visibility:",
    "深入研究": ":material/biotech:",
    "追蹤中": ":material/bookmark_added:",
    "已剔除": ":material/block:",
}

# 預設產業大分類建議（使用者仍可輸入自訂分類）
DEFAULT_SECTORS: list[str] = [
    "半導體",
    "光通訊與矽光子",
    "AI 伺服器與散熱",
    "資訊服務與資安",
    "通信網路與網安硬體",
    "電子週邊與金融支付設備",
    "電子零組件與利基設備",
    "電腦及週邊設備",
    "光電與綠能材料",
    "綠能環保與廠務工程",
    "電機機械",
    "化工材料",
    "生技醫療",
    "傳產與消費利基",
    "其他",
]


class UpdateHistoryItem(TypedDict):
    """個股歷次更新動態紀錄。"""

    date: str
    note: str


class StockRecord(TypedDict):
    """單檔陌生股／冷門股研究紀錄。"""

    code: str
    name: str
    market: str
    sector: str
    sub_sector: str
    industry_position: str
    products: str
    competitive_advantage: str
    summary: str
    supply_chain_role: str
    tags: list[str]
    status: str
    rating: int
    added_date: str
    last_mentioned_date: str
    mention_count: int
    notes: str
    update_history: list[UpdateHistoryItem]
    is_demo: bool
    market_cap_ntd_b: float | None
    market_cap_updated_at: str


def today_str() -> str:
    """回傳今日 YYYY-MM-DD 字串。"""
    return date.today().isoformat()


def normalize_tags(raw_tags: Any) -> list[str]:
    """將標籤正規化為去重、去空白的字串陣列。"""
    if raw_tags is None:
        return []
    if isinstance(raw_tags, str):
        # 支援逗號、頓號或空白分隔
        normalized_str = raw_tags.replace("、", ",").replace("，", ",")
        items = [part.strip() for part in normalized_str.split(",")]
    elif isinstance(raw_tags, list):
        items = [str(part).strip() for part in raw_tags]
    else:
        items = [str(raw_tags).strip()]

    seen: set[str] = set()
    result: list[str] = []
    for tag in items:
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result


def normalize_record(raw: dict[str, Any]) -> StockRecord:
    """確保單筆股票資料具備完整欄位與正確型別。"""
    today = today_str()
    code = str(raw.get("code", "")).strip().upper()
    name = str(raw.get("name", "")).strip()
    market = str(raw.get("market", "上市")).strip() or "上市"
    if market not in MARKET_OPTIONS:
        market = "上市"

    status = str(raw.get("status", "待觀察")).strip() or "待觀察"
    if status not in STATUS_OPTIONS:
        status = "待觀察"

    try:
        rating = int(raw.get("rating", 0))
    except (TypeError, ValueError):
        rating = 0
    rating = max(0, min(5, rating))

    added_date = str(raw.get("added_date") or today).strip()
    last_mentioned_date = str(raw.get("last_mentioned_date") or added_date).strip()

    try:
        mention_count = max(1, int(raw.get("mention_count", 1)))
    except (TypeError, ValueError):
        mention_count = 1

    raw_history = raw.get("update_history")
    history: list[UpdateHistoryItem] = []
    if isinstance(raw_history, list):
        for item in raw_history:
            if isinstance(item, dict) and str(item.get("note", "")).strip():
                history.append(
                    {
                        "date": str(item.get("date") or last_mentioned_date).strip(),
                        "note": str(item.get("note", "")).strip(),
                    }
                )
    if not history:
        history = [{"date": added_date, "note": "初次建檔收錄"}]

    raw_cap = raw.get("market_cap_ntd_b")
    try:
        cap_val: float | None = round(float(raw_cap), 2) if raw_cap is not None and float(raw_cap) > 0 else None
    except (TypeError, ValueError):
        cap_val = None

    return {
        "code": code,
        "name": name,
        "market": market,
        "sector": str(raw.get("sector", "其他")).strip() or "其他",
        "sub_sector": str(raw.get("sub_sector", "未分類")).strip() or "未分類",
        "industry_position": str(raw.get("industry_position", "")).strip(),
        "products": str(raw.get("products", "")).strip(),
        "competitive_advantage": str(raw.get("competitive_advantage", "")).strip(),
        "summary": str(raw.get("summary", "")).strip(),
        "supply_chain_role": str(raw.get("supply_chain_role", "")).strip(),
        "tags": normalize_tags(raw.get("tags")),
        "status": status,
        "rating": rating,
        "added_date": added_date,
        "last_mentioned_date": last_mentioned_date,
        "mention_count": mention_count,
        "notes": str(raw.get("notes", "")).strip(),
        "update_history": history,
        "is_demo": bool(raw.get("is_demo", False)),
        "market_cap_ntd_b": cap_val,
        "market_cap_updated_at": str(raw.get("market_cap_updated_at", "")).strip(),
    }


def build_external_links(code: str, market: str = "上市") -> dict[str, str]:
    """依台股代號與市場別自動組裝常用外部研究網站連結。"""
    clean_code = str(code).strip().upper()
    tv_prefix = "TPEX" if market in {"上櫃", "興櫃"} else "TWSE"
    yahoo_suffix = ".TWO" if market in {"上櫃", "興櫃"} else ".TW"
    return {
        "Goodinfo": f"https://goodinfo.tw/tw/StockDetail.asp?STOCK_ID={clean_code}",
        "財報狗": f"https://statementdog.com/analysis/{clean_code}",
        "Yahoo 股市": f"https://tw.stock.yahoo.com/quote/{clean_code}{yahoo_suffix}",
        "TradingView": f"https://www.tradingview.com/symbols/{tv_prefix}-{clean_code}/",
        "玩股網": f"https://www.wantgoo.com/stock/{clean_code}",
    }


def format_stars(rating: int) -> str:
    """將 0~5 整數星等格式化為易讀文字（不單靠顏色傳達意義）。"""
    safe = max(0, min(5, int(rating)))
    if safe == 0:
        return "未評分"
    return "★" * safe + "☆" * (5 - safe) + f" ({safe}/5)"
