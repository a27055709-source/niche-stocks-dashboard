"""陌生股＆冷門股研究儀表板 — 主入口程式。

執行方式：
    streamlit run streamlit_app.py --server.port 8502
"""

from __future__ import annotations

import streamlit as st

from niche_stocks.models import MARKET_OPTIONS, STATUS_OPTIONS
from niche_stocks.repository import StockRepositoryError
from niche_stocks.ui_helpers import (
    AppContext,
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

all_stocks = db["stocks"]
all_sectors = sorted({s["sector"] for s in all_stocks})
all_tags = sorted({tag for s in all_stocks for tag in s["tags"]})
read_only = is_read_only_mode()


def _reset_filters() -> None:
    """一鍵重設側邊欄所有篩選條件（含 URL 綁定欄位）。"""
    st.session_state["q_search"] = ""
    st.session_state["f_markets"] = []
    st.session_state["f_sectors"] = []
    st.session_state["f_sub_sectors"] = []
    st.session_state["f_statuses"] = []
    st.session_state["f_tags"] = []
    st.session_state["f_min_rating"] = "全部"
    st.session_state["f_date_window"] = "全部期間"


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
        placeholder="代號、股名、產品、競爭力、標籤或筆記...",
        key="q_search",
    )

    statuses = st.pills(
        "研究狀態",
        STATUS_OPTIONS,
        selection_mode="multi",
        default=[],
        key="f_statuses",
        bind="query-params",
        help="未選取時代表顯示所有狀態。",
    )

    markets = st.pills(
        "市場別",
        MARKET_OPTIONS,
        selection_mode="multi",
        default=[],
        key="f_markets",
        help="未選取時代表包含上市、上櫃與興櫃。",
    )

    sectors = st.multiselect(
        "所屬產業大分類",
        options=all_sectors,
        key="f_sectors",
        bind="query-params",
        placeholder="全部產業大分類",
    )

    # 細分類選項依已選大分類自動收斂，提升篩選精準度
    sub_sector_pool = [s for s in all_stocks if not sectors or s["sector"] in sectors]
    available_sub_sectors = sorted({s["sub_sector"] for s in sub_sector_pool})
    # 若先前選擇的細分類已不在收斂後選項內，於篩選前先安全過濾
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

    min_rating_label = st.segmented_control(
        "最低研究星等",
        ["全部", "3★+", "4★+", "5★"],
        default="全部",
        required=True,
        key="f_min_rating",
    )

    date_window = st.segmented_control(
        "最近提及期間",
        ["全部期間", "今日", "近 7 天", "近 30 天"],
        default="全部期間",
        required=True,
        key="f_date_window",
    )

    st.divider()
    if read_only:
        st.markdown(":green-badge[:material/public: 公開唯讀模式]")
    else:
        st.markdown(":blue-badge[:material/edit: 本機編輯模式]")
        st.button(
            "重新讀取本地資料庫",
            icon=":material/sync:",
            on_click=invalidate_data_cache,
            width="stretch",
            key="btn_reload_db",
        )
    st.caption(
        f"收錄總數：{len(all_stocks)} 檔  \n"
        f"最後更新：{db['updated_at']}"
    )

filtered_stocks, filter_summary = filter_stocks(
    all_stocks,
    query=query or "",
    markets=list(markets or []),
    sectors=list(sectors or []),
    sub_sectors=list(sub_sectors or []),
    statuses=list(statuses or []),
    tags=list(tags or []),
    min_rating_label=min_rating_label or "全部",
    date_window=date_window or "全部期間",
)

st.session_state["_app_ctx"] = AppContext(
    all_stocks=all_stocks,
    filtered_stocks=filtered_stocks,
    updated_at=db["updated_at"],
    active_filter_summary=filter_summary,
    read_only=read_only,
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
