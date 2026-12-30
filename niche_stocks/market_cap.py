"""台股市值（新台幣億元）即時抓取與大／中／小型股分級模組。

分級門檻（新台幣）：
- 大型股：>= 500 億
- 中型股：100 ～ 500 億
- 小型股：< 100 億
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from typing import Iterable

CAP_TIER_OPTIONS: list[str] = ["大型股", "中型股", "小型股"]

CAP_TIER_BADGE_COLORS: dict[str, str] = {
    "大型股": "orange",
    "中型股": "blue",
    "小型股": "green",
    "待更新": "gray",
}


def classify_market_cap(cap_ntd_b: float | None) -> str:
    """依台股市值（新台幣億元）判定大型股／中型股／小型股。"""
    if cap_ntd_b is None or cap_ntd_b <= 0:
        return "待更新"
    if cap_ntd_b >= 500.0:
        return "大型股"
    if cap_ntd_b >= 100.0:
        return "中型股"
    return "小型股"


def cap_tier_badge_markdown(cap_ntd_b: float | None) -> str:
    """回傳結合顏色與文字的市值分級徽章（不單靠顏色傳達意義）。"""
    tier = classify_market_cap(cap_ntd_b)
    color = CAP_TIER_BADGE_COLORS.get(tier, "gray")
    return f":{color}-badge[{tier}]"


def format_market_cap_ntd_b(cap_ntd_b: float | None) -> str:
    """將市值（億元）格式化為精簡易讀字串。"""
    if cap_ntd_b is None or cap_ntd_b <= 0:
        return "—"
    if cap_ntd_b >= 1000:
        return f"{cap_ntd_b:,.0f} 億"
    if cap_ntd_b >= 100:
        return f"{cap_ntd_b:.0f} 億"
    return f"{cap_ntd_b:.1f} 億"


def _fetch_one_market_cap_ntd_b(code: str, market: str) -> float | None:
    """透過 yfinance 查詢單檔台股最新市值（新台幣億元），自動於 .TW / .TWO 備援重試。"""
    try:
        import yfinance as yf
    except Exception:  # noqa: BLE001
        return None

    clean_code = str(code).strip().upper()
    primary_suffix = ".TWO" if market in {"上櫃", "興櫃"} else ".TW"
    fallback_suffix = ".TW" if primary_suffix == ".TWO" else ".TWO"

    for suffix in (primary_suffix, fallback_suffix):
        symbol = f"{clean_code}{suffix}"
        try:
            ticker = yf.Ticker(symbol)
            raw_cap = None
            try:
                raw_cap = ticker.fast_info.get("marketCap")
            except Exception:  # noqa: BLE001
                raw_cap = None
            if not raw_cap or raw_cap <= 0:
                try:
                    info = ticker.info or {}
                    raw_cap = info.get("marketCap")
                except Exception:  # noqa: BLE001
                    raw_cap = None
            if raw_cap and float(raw_cap) > 0:
                # 台股 Yahoo Finance 回傳幣別為新台幣（元），除以 1e8 換算為「億元」
                return round(float(raw_cap) / 1e8, 2)
        except Exception:  # noqa: BLE001
            continue
    return None


def fetch_market_caps_batch(items: Iterable[tuple[str, str]], max_workers: int = 8) -> dict[str, float]:
    """平行抓取多檔台股最新市值（新台幣億元），回傳 {code: cap_ntd_b}。"""
    if os.environ.get("NICHE_STOCKS_SKIP_LIVE_CAP", "").strip().lower() in {"1", "true", "yes"}:
        return {}

    pairs = [(str(code).strip().upper(), str(market).strip()) for code, market in items if str(code).strip()]
    if not pairs:
        return {}

    results: dict[str, float] = {}
    worker_count = min(max_workers, len(pairs))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        future_map = {
            executor.submit(_fetch_one_market_cap_ntd_b, code, market): code
            for code, market in pairs
        }
        for future in as_completed(future_map):
            code = future_map[future]
            try:
                cap = future.result()
                if cap is not None and cap > 0:
                    results[code] = cap
            except Exception:  # noqa: BLE001
                continue
    return results
