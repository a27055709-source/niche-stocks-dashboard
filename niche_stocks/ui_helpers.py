"""儀表板共用資料載入快取、篩選引擎與 UI 元件（含右側詳情／即時編輯抽屜）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import os
from pathlib import Path
from typing import Any

import streamlit as st

from niche_stocks.market_cap import (
    cap_tier_badge_markdown,
    classify_market_cap,
    fetch_market_caps_batch,
    format_market_cap_ntd_b,
)
from niche_stocks.models import (
    DEFAULT_SECTORS,
    MARKET_OPTIONS,
    STATUS_BADGE_COLORS,
    STATUS_ICONS,
    STATUS_OPTIONS,
    StockRecord,
    build_external_links,
    format_stars,
    normalize_tags,
)
from niche_stocks.repository import (
    STOCKS_FILE,
    load_database,
    update_single_stock,
)


@dataclass(frozen=True)
class AppContext:
    """側邊欄全域篩選後傳遞給各分頁的共用上下文。"""

    all_stocks: list[StockRecord]
    filtered_stocks: list[StockRecord]
    updated_at: str
    active_filter_summary: str
    read_only: bool
    live_cap_count: int


def is_read_only_mode() -> bool:
    """判斷目前是否為公開唯讀模式。

    優先順序：
    1. 環境變數 `NICHE_STOCKS_READ_ONLY`（"1"/"true" 強制唯讀，"0"/"false" 強制可編輯）。
    2. Streamlit Cloud Secrets 中的 `READ_ONLY`。
    3. 自動偵測 Streamlit Community Cloud 執行環境（`/mount/src` 或 `STREAMLIT_SHARING_MODE`），
       上雲後預設即為公開唯讀，避免陌生訪客修改資料。
    """
    env_flag = os.environ.get("NICHE_STOCKS_READ_ONLY")
    if env_flag is not None and env_flag.strip() != "":
        return env_flag.strip().lower() in {"1", "true", "yes", "on"}

    try:
        if "READ_ONLY" in st.secrets:
            return bool(st.secrets["READ_ONLY"])
    except Exception:  # noqa: BLE001
        pass

    if os.environ.get("STREAMLIT_SHARING_MODE"):
        return True
    if Path(__file__).resolve().as_posix().startswith("/mount/src/"):
        return True
    return False


@st.cache_data(show_spinner=False)
def _load_db_cached(mtime_ns: int) -> dict[str, Any]:
    """依本地 JSON 修改時間快取資料；檔案一旦外部更新即自動失效重新讀取。"""
    _ = mtime_ns
    return load_database(STOCKS_FILE)


def get_database_snapshot() -> dict[str, Any]:
    """取得最新資料庫快照（自動偵測檔案變動）。"""
    mtime_ns = STOCKS_FILE.stat().st_mtime_ns if STOCKS_FILE.exists() else 0
    return _load_db_cached(mtime_ns)


@st.cache_data(ttl="6h", show_spinner=False)
def _fetch_live_caps_cached(code_market_pairs: tuple[tuple[str, str], ...]) -> dict[str, float]:
    """每 6 小時自動抓一次台股最新市值，避免重複請求拖慢畫面。"""
    return fetch_market_caps_batch(code_market_pairs)


def enrich_stocks_with_live_market_cap(stocks: list[StockRecord]) -> tuple[list[StockRecord], int]:
    """合併即時市值與本地快照：優先使用 6 小時快取的即時市值，無值則退回 JSON 備援快照。"""
    pairs = tuple(sorted((s["code"], s["market"]) for s in stocks))
    live_caps = _fetch_live_caps_cached(pairs)
    enriched: list[StockRecord] = []
    live_hits = 0
    for rec in stocks:
        copied = dict(rec)
        live_val = live_caps.get(rec["code"])
        if live_val is not None and live_val > 0:
            copied["market_cap_ntd_b"] = live_val
            live_hits += 1
        enriched.append(copied)  # type: ignore[arg-type]
    return enriched, live_hits


def invalidate_data_cache() -> None:
    """主動清除資料與市值快取，確保即時存檔或手動重新讀取時更新畫面。"""
    _load_db_cached.clear()
    _fetch_live_caps_cached.clear()


def status_badge_markdown(status: str) -> str:
    """回傳結合圖示、顏色與文字的狀態徽章（不單靠顏色傳達意義）。"""
    color = STATUS_BADGE_COLORS.get(status, "gray")
    icon = STATUS_ICONS.get(status, ":material/label:")
    return f":{color}-badge[{icon} {status}]"


def market_badge_markdown(market: str) -> str:
    """回傳市場別徽章。"""
    color_map = {"上市": "blue", "上櫃": "violet", "興櫃": "orange"}
    color = color_map.get(market, "gray")
    return f":{color}-badge[{market}]"


def filter_stocks(
    stocks: list[StockRecord],
    *,
    query: str,
    markets: list[str],
    sectors: list[str],
    sub_sectors: list[str],
    statuses: list[str],
    tags: list[str],
    min_rating_label: str,
    date_window: str,
    cap_tiers: list[str] | None = None,
) -> tuple[list[StockRecord], str]:
    """依側邊欄多維度條件篩選股票，並回傳可讀的篩選摘要文字。"""
    rating_thresholds = {"全部": 0, "3★+": 3, "4★+": 4, "5★": 5}
    min_rating = rating_thresholds.get(min_rating_label, 0)

    today = date.today()
    min_date_str: str | None = None
    if date_window == "今日":
        min_date_str = today.isoformat()
    elif date_window == "近 7 天":
        min_date_str = (today - timedelta(days=7)).isoformat()
    elif date_window == "近 30 天":
        min_date_str = (today - timedelta(days=30)).isoformat()

    q = query.strip().lower()
    result: list[StockRecord] = []

    for rec in stocks:
        if markets and rec["market"] not in markets:
            continue
        if sectors and rec["sector"] not in sectors:
            continue
        if sub_sectors and rec["sub_sector"] not in sub_sectors:
            continue
        if statuses and rec["status"] not in statuses:
            continue
        if tags and not any(t in rec["tags"] for t in tags):
            continue
        if cap_tiers:
            tier = classify_market_cap(rec.get("market_cap_ntd_b"))
            if tier not in cap_tiers:
                continue
        if min_rating > 0 and rec["rating"] < min_rating:
            continue
        if min_date_str and rec["last_mentioned_date"] < min_date_str:
            continue
        if q:
            searchable = " ".join(
                [
                    rec["code"],
                    rec["name"],
                    rec["market"],
                    rec["sector"],
                    rec["sub_sector"],
                    rec["industry_position"],
                    rec["products"],
                    rec["competitive_advantage"],
                    rec["summary"],
                    rec["supply_chain_role"],
                    " ".join(rec["tags"]),
                    rec["notes"],
                ]
            ).lower()
            if q not in searchable:
                continue
        result.append(rec)

    summary_parts: list[str] = []
    if q:
        summary_parts.append(f"關鍵字「{query.strip()}」")
    if markets:
        summary_parts.append("市場：" + "、".join(markets))
    if sectors:
        summary_parts.append("產業：" + "、".join(sectors))
    if sub_sectors:
        summary_parts.append("細分類：" + "、".join(sub_sectors))
    if statuses:
        summary_parts.append("狀態：" + "、".join(statuses))
    if tags:
        summary_parts.append("標籤：" + "、".join(tags))
    if cap_tiers:
        summary_parts.append("市值：" + "、".join(cap_tiers))
    if min_rating > 0:
        summary_parts.append(f"星等：{min_rating_label}")
    if date_window != "全部期間":
        summary_parts.append(f"提及時間：{date_window}")

    summary = "｜".join(summary_parts) if summary_parts else "目前顯示全部收錄股票（無篩選條件）"
    return result, summary


def render_card_header(title: str, caption: str | None = None) -> None:
    """一致的卡片標題列。"""
    st.markdown(f"**{title}**")
    if caption:
        st.caption(caption)


@st.dialog("個股研究詳情", width="medium", position="right", icon=":material/fact_check:")
def open_stock_drawer(code: str, all_existing_tags: list[str], *, read_only: bool = False) -> None:
    """右側抽屜：呈現單檔股票完整研究資訊；本機模式另支援即時編輯狀態、星等、標籤與筆記。"""
    db = get_database_snapshot()
    stock = next((s for s in db["stocks"] if s["code"] == code), None)
    if stock is None:
        st.error(f"找不到代號 {code} 的研究紀錄。", title="讀取個股失敗", icon=":material/error:")
        return

    # 頂部摘要列
    header_badges = [
        market_badge_markdown(stock["market"]),
        cap_tier_badge_markdown(stock.get("market_cap_ntd_b")),
        f":gray-badge[:material/category: {stock['sector']} › {stock['sub_sector']}]",
    ]
    if stock["is_demo"]:
        header_badges.append(":violet-badge[:material/science: 示範資料]")

    st.subheader(f"{stock['name']}（{stock['code']}）", anchor=False)
    st.markdown(" ".join(header_badges))
    st.caption(
        f"市值：{format_market_cap_ntd_b(stock.get('market_cap_ntd_b'))}  ｜  "
        f"初次收錄：{stock['added_date']}  ｜  "
        f"最近提及：{stock['last_mentioned_date']}（累計 {stock['mention_count']} 次）"
    )

    # 外部研究快速連結
    links = build_external_links(stock["code"], stock["market"])
    with st.container(horizontal=True):
        for site_name, url in links.items():
            st.link_button(
                site_name,
                url,
                icon=":material/open_in_new:",
                type="secondary",
            )

    st.divider()

    # 核心研究內容卡片（精簡 2 行硬派呈現，避免重複）
    with st.container(border=True):
        st.markdown("**產品**")
        st.write(stock["products"] or "尚未填寫核心產品。")

        st.markdown("**地位＆強項**")
        st.write(stock["competitive_advantage"] or stock["industry_position"] or "尚未填寫地位與強項。")

        if stock["tags"]:
            st.markdown("**題材與關鍵字標籤**")
            st.markdown(" ".join(f":blue-badge[{tag}]" for tag in stock["tags"]))

        if read_only and stock["notes"]:
            st.markdown("**研究備註**")
            st.write(stock["notes"])

    if read_only:
        st.info(
            "目前網站為公開唯讀瀏覽模式，僅供查閱研究內容、篩選與匯出；資料更新由維護端定期同步。",
            title="公開唯讀模式",
            icon=":material/public:",
        )
    else:
        # 即時編輯表單（狀態、星等、標籤、個人筆記 + 選填核心欄位微調）
        st.markdown("### 即時更新個人研究狀態與筆記")
        with st.form(key=f"edit_stock_form_{code}", border=True):
            col_status, col_stars = st.columns([3, 2], vertical_alignment="bottom")
            with col_status:
                new_status = st.segmented_control(
                    "研究狀態",
                    STATUS_OPTIONS,
                    default=stock["status"],
                    selection_mode="single",
                    key=f"drawer_status_{code}",
                )
            with col_stars:
                st.markdown("**研究星等（1～5 顆星）**")
                default_star_idx = (stock["rating"] - 1) if stock["rating"] > 0 else None
                star_selection = st.feedback(
                    "stars",
                    default=default_star_idx,
                    key=f"drawer_stars_{code}",
                )

            tag_options = sorted(set(all_existing_tags) | set(stock["tags"]))
            selected_tags = st.multiselect(
                "題材／關鍵字標籤",
                options=tag_options,
                default=stock["tags"],
                key=f"drawer_tags_{code}",
                help="可選擇既有標籤，或在下方補充新標籤（以逗號分隔）。",
            )
            extra_tags_text = st.text_input(
                "新增自訂標籤（選填，以逗號或頓號分隔）",
                placeholder="例如：低基期轉機、設備在地化",
                key=f"drawer_extra_tags_{code}",
            )

            new_notes = st.text_area(
                "個人研究備註（想法、法說會重點、待確認疑問或進場觀察條件）",
                value=stock["notes"],
                height=130,
                key=f"drawer_notes_{code}",
                placeholder="寫下你對這檔股票的觀察重點，按下方「儲存變更」就會自動存回本地 JSON 並備份...",
            )

            history_note = st.text_input(
                "本次更新動態紀錄（選填，留空則不新增時間軸條目）",
                placeholder="例如：看完法說會，毛利率展望優於預期",
                key=f"drawer_hist_note_{code}",
            )

            # 進階：允許使用者微調核心研究欄位
            with st.expander("進階：微調產業分類與公司研究內容", icon=":material/tune:"):
                c1, c2, c3 = st.columns(3)
                with c1:
                    edit_market = st.selectbox(
                        "市場別",
                        MARKET_OPTIONS,
                        index=MARKET_OPTIONS.index(stock["market"]) if stock["market"] in MARKET_OPTIONS else 0,
                        key=f"drawer_market_{code}",
                    )
                with c2:
                    sector_choices = sorted(set(DEFAULT_SECTORS) | {stock["sector"]})
                    edit_sector = st.selectbox(
                        "所屬產業大分類",
                        sector_choices,
                        index=sector_choices.index(stock["sector"]),
                        key=f"drawer_sector_{code}",
                    )
                with c3:
                    edit_sub_sector = st.text_input(
                        "產業細分類",
                        value=stock["sub_sector"],
                        key=f"drawer_sub_sector_{code}",
                    )

                edit_role = st.text_input(
                    "供應鏈定位",
                    value=stock["supply_chain_role"],
                    key=f"drawer_role_{code}",
                )
                edit_position = st.text_area(
                    "產業地位（市佔／排名／利基定位）",
                    value=stock["industry_position"],
                    height=75,
                    key=f"drawer_position_{code}",
                )
                edit_moat = st.text_area(
                    "主要競爭力在哪",
                    value=stock["competitive_advantage"],
                    height=85,
                    key=f"drawer_moat_{code}",
                )
                edit_products = st.text_area(
                    "核心產品是什麼",
                    value=stock["products"],
                    height=80,
                    key=f"drawer_products_{code}",
                )
                edit_summary = st.text_area(
                    "公司簡述（2～3 句）",
                    value=stock["summary"],
                    height=80,
                    key=f"drawer_summary_{code}",
                )

            submitted = st.form_submit_button(
                "儲存變更至本地資料庫",
                icon=":material/save:",
                type="primary",
                width="stretch",
            )

        if submitted:
            final_status = new_status or stock["status"]
            final_rating = (star_selection + 1) if star_selection is not None else 0
            final_tags = normalize_tags(list(selected_tags) + normalize_tags(extra_tags_text))
            try:
                update_single_stock(
                    code=stock["code"],
                    updates={
                        "status": final_status,
                        "rating": final_rating,
                        "tags": final_tags,
                        "notes": new_notes.strip(),
                        "market": edit_market,
                        "sector": edit_sector,
                        "sub_sector": edit_sub_sector.strip() or stock["sub_sector"],
                        "supply_chain_role": edit_role.strip(),
                        "industry_position": edit_position.strip(),
                        "summary": edit_summary.strip(),
                        "products": edit_products.strip(),
                        "competitive_advantage": edit_moat.strip(),
                    },
                    history_note=history_note.strip() or None,
                )
                invalidate_data_cache()
                st.toast(f"已儲存 {stock['code']} {stock['name']} 並自動建立備份", icon=":material/check_circle:")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(f"寫入本地資料庫時發生錯誤：{exc}", title="儲存失敗", icon=":material/error:")

    # 歷次提及與更新時間軸
    st.markdown("### 歷次收錄與動態紀錄")
    history_items = list(reversed(stock.get("update_history", [])))
    if not history_items:
        st.caption("尚無歷次更新紀錄。")
    else:
        for item in history_items:
            st.markdown(f"- **`{item['date']}`** — {item['note']}")
