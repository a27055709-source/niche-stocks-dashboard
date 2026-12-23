"""主頁：免左右拉動之極簡 4 欄研究總表與卡片視圖。"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from niche_stocks.models import StockRecord, build_external_links, today_str
from niche_stocks.repository import dataframe_to_csv_bytes
from niche_stocks.ui_helpers import (
    AppContext,
    market_badge_markdown,
    open_stock_drawer,
)

ctx: AppContext = st.session_state["_app_ctx"]
all_stocks = ctx.all_stocks
filtered_stocks = ctx.filtered_stocks
read_only = ctx.read_only
all_tags = sorted({tag for s in all_stocks for tag in s["tags"]})


def _build_research_summary_cell(stock: StockRecord) -> str:
    """將產業地位、競爭力、核心產品、供應鏈定位與公司簡述整併為單一結構化重點欄。"""
    parts: list[str] = []
    if stock["industry_position"]:
        parts.append(f"**地位**：{stock['industry_position']}")
    if stock["competitive_advantage"]:
        parts.append(f"**競爭力**：{stock['competitive_advantage']}")
    if stock["products"]:
        parts.append(f"**產品**：{stock['products']}")
    if stock["supply_chain_role"]:
        parts.append(f"**供應鏈**：{stock['supply_chain_role']}")
    if stock["summary"]:
        parts.append(f"**簡述**：{stock['summary']}")
    return "  \n".join(parts)


# 頁首標題與檢視模式切換
with st.container(horizontal=True, vertical_alignment="center"):
    st.title("陌生股＆冷門股研究總表", anchor=False)
    view_mode = st.segmented_control(
        "檢視模式",
        ["精簡總表", "研究卡片"],
        default="精簡總表",
        required=True,
        label_visibility="collapsed",
        key="board_view_mode",
    )

st.caption(f"篩選範圍：{ctx.active_filter_summary}")

# 精簡 3 張核心 KPI 卡
sector_count = len({s["sector"] for s in filtered_stocks})
sub_sector_count = len({s["sub_sector"] for s in filtered_stocks})
tag_count = len({tag for s in filtered_stocks for tag in s["tags"]})

with st.grid(3, gap="medium"):
    st.metric(
        "符合條件檔數",
        f"{len(filtered_stocks)} 檔",
        delta=f"總庫 {len(all_stocks)} 檔",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "涵蓋產業分類",
        f"{sector_count} 大類",
        delta=f"{sub_sector_count} 個細分類",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "涵蓋題材標籤",
        f"{tag_count} 項",
        delta="可於左側多條件篩選",
        delta_color="off",
        border=True,
        height="stretch",
    )

if not filtered_stocks:
    st.warning(
        "目前沒有符合側邊欄條件的股票。你可以放寬搜尋關鍵字或點擊左側「重設」按鈕恢復全部清單。",
        title="查無符合條件的股票",
        icon=":material/search_off:",
    )
    st.stop()

# 快速工具列：排序與匯出 CSV
today = today_str()
with st.container(horizontal=True, vertical_alignment="bottom"):
    sort_by = st.selectbox(
        "排序方式",
        [
            "產業大分類",
            "股票代號（小→大）",
            "最近更新（新→舊）",
        ],
        key="board_sort_by",
    )
    st.download_button(
        f"匯出目前清單 CSV（{len(filtered_stocks)} 檔）",
        data=dataframe_to_csv_bytes(filtered_stocks),
        file_name=f"niche_stocks_{today}.csv",
        mime="text/csv",
        icon=":material/download:",
        key="btn_export_filtered_csv",
    )

# 套用排序
sorted_stocks = list(filtered_stocks)
if sort_by == "產業大分類":
    sorted_stocks.sort(key=lambda s: (s["sector"], s["sub_sector"], s["code"]))
elif sort_by == "股票代號（小→大）":
    sorted_stocks.sort(key=lambda s: s["code"])
elif sort_by == "最近更新（新→舊）":
    sorted_stocks.sort(key=lambda s: (s["last_mentioned_date"], s["added_date"], s["code"]), reverse=True)

drawer_target_code: str | None = None

if view_mode == "精簡總表":
    rows = []
    for s in sorted_stocks:
        links = build_external_links(s["code"], s["market"])
        rows.append(
            {
                "代號": f"`{s['code']}`  \n{market_badge_markdown(s['market'])}",
                "股名": f"**{s['name']}**  \n[Goodinfo]({links['Goodinfo']}) · [財報狗]({links['財報狗']})",
                "產業分類": f"**{s['sector']}**  \n{s['sub_sector']}",
                "研究重點總覽": _build_research_summary_cell(s),
            }
        )
    table_df = pd.DataFrame(rows)
    st.table(
        table_df,
        border="horizontal",
        width="stretch",
        height="content",
        hide_index=True,
        alt="台股陌生股與冷門股 4 欄精簡研究總表，整合產業地位、主要競爭力、核心產品、供應鏈定位與公司簡述",
    )

    # 本機編輯模式下保留快速開啟抽屜編輯功能；公開唯讀模式保持頁面純淨
    if not read_only:
        with st.container(horizontal=True, vertical_alignment="bottom"):
            quick_options = [f"{s['code']} {s['name']}（{s['sector']}）" for s in sorted_stocks]
            picked_label = st.selectbox(
                "本機編輯：選擇個股開啟詳情抽屜修改資料或備註",
                options=quick_options,
                key="quick_pick_stock",
            )
            if st.button(
                "開啟編輯抽屜",
                icon=":material/edit_note:",
                type="primary",
                key="btn_open_quick_drawer",
            ):
                picked_idx = quick_options.index(picked_label)
                drawer_target_code = sorted_stocks[picked_idx]["code"]
else:
    # 研究卡片視圖：兩欄式報告卡片，免左右拉動
    for row_start in range(0, len(sorted_stocks), 2):
        row_items = sorted_stocks[row_start : row_start + 2]
        cols = st.columns(2, gap="medium")
        for col, s in zip(cols, row_items):
            with col:
                with st.container(border=True, height="stretch"):
                    with st.container(horizontal=True, vertical_alignment="center"):
                        st.markdown(f"### {s['name']} `{s['code']}`")
                        st.markdown(market_badge_markdown(s["market"]))

                    st.caption(f"**{s['sector']} › {s['sub_sector']}**")
                    st.markdown(_build_research_summary_cell(s))

                    if s["tags"]:
                        st.markdown(" ".join(f":blue-badge[{tag}]" for tag in s["tags"]))

                    st.divider()
                    links = build_external_links(s["code"], s["market"])
                    with st.container(horizontal=True, vertical_alignment="center"):
                        if not read_only:
                            if st.button(
                                "編輯資料",
                                icon=":material/edit_note:",
                                type="primary",
                                key=f"card_edit_{s['code']}",
                            ):
                                drawer_target_code = s["code"]
                        st.link_button("Goodinfo", links["Goodinfo"], icon=":material/open_in_new:")
                        st.link_button("財報狗", links["財報狗"], icon=":material/open_in_new:")
                        st.link_button("TradingView", links["TradingView"], icon=":material/open_in_new:")

if drawer_target_code:
    open_stock_drawer(drawer_target_code, all_tags, read_only=read_only)
