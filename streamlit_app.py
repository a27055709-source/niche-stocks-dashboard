"""陌生股＆冷門股研究儀表板 — 主入口程式。

執行方式：
    streamlit run streamlit_app.py --server.port 8502
"""

from __future__ import annotations

import streamlit as st

from niche_stocks.market_cap import CAP_TIER_OPTIONS
from niche_stocks.repository import StockRepositoryError
from niche_stocks.ui_helpers import (
    AppContext,
    enrich_stocks_with_live_market_cap,
    filter_stocks,
    get_database_snapshot,
    invalidate_data_cache,
    is_read_only_mode,
)

# 多頁應用不設全域 page_title，讓每個 st.Page 保留各自的瀏覽器分頁標題
st.set_page_config(
    page_icon=":material/radar:",
    layout="wide",
)

try:
    db = get_database_snapshot()
except StockRepositoryError as exc:
    st.error(str(exc), title="讀取本地股票資料庫失敗", icon=":material/error:")
    st.button("重新載入", icon=":material/refresh:", on_click=invalidate_data_cache)
    st.stop()

all_stocks, live_cap_count = enrich_stocks_with_live_market_cap(db["stocks"])
all_sectors = sorted({s["sector"] for s in all_stocks})
all_tags = sorted({tag for s in all_stocks for tag in s["tags"]})
read_only = is_read_only_mode()


def _reset_filters() -> None:
    """一鍵重設側邊欄所有篩選條件（含 URL 綁定欄位）。"""
    st.session_state["q_search"] = ""
    st.session_state["f_cap_tiers"] = []
    st.session_state["f_sectors"] = []
    st.session_state["f_sub_sectors"] = []
    st.session_state["f_tags"] = []


with st.sidebar:
    st.markdown("### 陌生股＆冷門股雷達")
    st.caption("台股利基標的持續追蹤研究庫")

    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown("**篩選條件**")
        st.button(
            "重設",
            icon=":material/restart_alt:",
            type="tertiary",
            on_click=_reset_filters,
            key="btn_reset_filters",
        )

    query = st.text_input(
        "全文搜尋",
        placeholder="輸入代號、股名、地位、競爭力或產品...",
        key="q_search",
    )

    cap_tiers = st.pills(
        "市值規模",
        CAP_TIER_OPTIONS,
        selection_mode="multi",
        default=[],
        key="f_cap_tiers",
        bind="query-params",
        help="大型股 ≥ 500 億｜中型股 100～500 億｜小型股 < 100 億（新台幣）",
    )

    sectors = st.multiselect(
        "所屬產業大分類",
        options=all_sectors,
        key="f_sectors",
        bind="query-params",
        placeholder="全部產業大分類",
    )

    # 細分類選項依已選大分類自動收斂
    sub_sector_pool = [s for s in all_stocks if not sectors or s["sector"] in sectors]
    available_sub_sectors = sorted({s["sub_sector"] for s in sub_sector_pool})
    if "f_sub_sectors" in st.session_state:
        st.session_state["f_sub_sectors"] = [
            v for v in st.session_state["f_sub_sectors"] if v in available_sub_sectors
        ]
    sub_sectors = st.multiselect(
        "產業細分類",
        options=available_sub_sectors,
        key="f_sub_sectors",
        placeholder="全部細分類",
    )

    tags = st.multiselect(
        "題材／關鍵字標籤",
        options=all_tags,
        key="f_tags",
        placeholder="篩選題材標籤（符合任一即顯示）",
    )

    st.divider()
    if read_only:
        st.markdown(":green-badge[:material/public: 公開唯讀模式]")
    else:
        st.markdown(":blue-badge[:material/edit: 本機編輯模式]")
        st.button(
            "重新讀取本地資料與市值",
            icon=":material/sync:",
            on_click=invalidate_data_cache,
            width="stretch",
            key="btn_reload_db",
        )
    cap_source_note = (
        f"市值即時更新（{live_cap_count}/{len(all_stocks)} 檔，每 6 小時快取）"
        if live_cap_count > 0
        else "市值使用離線快照（每 6 小時自動重試更新）"
    )
    st.caption(
        f"收錄總數：{len(all_stocks)} 檔  \n"
        f"{cap_source_note}  \n"
        f"資料更新：{db['updated_at']}"
    )

filtered_stocks, filter_summary = filter_stocks(
    all_stocks,
    query=query or "",
    markets=[],
    sectors=list(sectors or []),
    sub_sectors=list(sub_sectors or []),
    statuses=[],
    tags=list(tags or []),
    min_rating_label="全部",
    date_window="全部期間",
    cap_tiers=list(cap_tiers or []),
)

st.session_state["_app_ctx"] = AppContext(
    all_stocks=all_stocks,
    filtered_stocks=filtered_stocks,
    updated_at=db["updated_at"],
    active_filter_summary=filter_summary,
    read_only=read_only,
    live_cap_count=live_cap_count,
)

pg = st.navigation(
    [
        st.Page(
            "app_pages/research_board.py",
            title="陌生股研究總表",
            icon=":material/table_view:",
            default=True,
        ),
        st.Page(
            "app_pages/industry_radar.py",
            title="產業雷達與分布",
            icon=":material/donut_large:",
        ),
        st.Page(
            "app_pages/data_manager.py",
            title="匯出與資料說明" if read_only else "資料管理與匯出",
            icon=":material/download:" if read_only else ":material/database:",
        ),
    ]
)
pg.run()
