"""主頁：免左右拉動之極簡 5 欄研究總表（含市值大／中／小型股）與卡片視圖。"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from niche_stocks.market_cap import (
    cap_tier_badge_markdown,
    classify_market_cap,
    format_market_cap_ntd_b,
)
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


def _safe_md(text: str) -> str:
    """避免半形 ~ 觸發 Markdown 刪除線，或 $ 誤觸 LaTeX 公式。"""
    return text.replace("~", "～").replace("$", r"\$")


def _build_research_summary_cell(stock: StockRecord) -> str:
    """以精簡 2 行硬派格式呈現核心產品與地位＆強項，避免重複與官話。"""
    parts: list[str] = []
    if stock["products"]:
        parts.append(f"**產品**：{_safe_md(stock['products'])}")
    strength = stock["competitive_advantage"] or stock["industry_position"]
    if strength:
        parts.append(f"**地位＆強項**：{_safe_md(strength)}")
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

st.caption(f"篩選範圍：{ctx.active_filter_summary}  ｜  市值標準：大型 ≥ 500 億・中型 100～500 億・小型 < 100 億（新台幣）")

# 精簡 4 張核心 KPI 卡
sector_count = len({s["sector"] for s in filtered_stocks})
sub_sector_count = len({s["sub_sector"] for s in filtered_stocks})
large_cnt = sum(1 for s in filtered_stocks if classify_market_cap(s.get("market_cap_ntd_b")) == "大型股")
mid_cnt = sum(1 for s in filtered_stocks if classify_market_cap(s.get("market_cap_ntd_b")) == "中型股")
small_cnt = sum(1 for s in filtered_stocks if classify_market_cap(s.get("market_cap_ntd_b")) == "小型股")

with st.grid(4, gap="medium"):
    st.metric(
        "符合條件檔數",
        f"{len(filtered_stocks)} 檔",
        delta=f"總庫 {len(all_stocks)} 檔",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "大型／中型股",
        f"{large_cnt} 大・{mid_cnt} 中",
        delta="≥500億 / 100～500億",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "小型股（<100 億）",
        f"{small_cnt} 檔",
        delta=f"占比 {(small_cnt / len(filtered_stocks) * 100):.0f}%" if filtered_stocks else "占比 0%",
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
            "市值（大→小）",
            "市值（小→大）",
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
elif sort_by == "市值（大→小）":
    sorted_stocks.sort(key=lambda s: (s.get("market_cap_ntd_b") is not None, s.get("market_cap_ntd_b") or 0.0), reverse=True)
elif sort_by == "市值（小→大）":
    sorted_stocks.sort(key=lambda s: (s.get("market_cap_ntd_b") is None, s.get("market_cap_ntd_b") or float("inf")))
elif sort_by == "股票代號（小→大）":
    sorted_stocks.sort(key=lambda s: s["code"])
elif sort_by == "最近更新（新→舊）":
    sorted_stocks.sort(key=lambda s: (s["last_mentioned_date"], s["added_date"], s["code"]), reverse=True)

drawer_target_code: str | None = None

if view_mode == "精簡總表":
    rows = []
    for s in sorted_stocks:
        links = build_external_links(s["code"], s["market"])
        cap_val = s.get("market_cap_ntd_b")
        rows.append(
            {
                "代號": f"`{s['code']}`  \n{market_badge_markdown(s['market'])}",
                "股名": f"**{s['name']}**  \n[Goodinfo]({links['Goodinfo']}) · [財報狗]({links['財報狗']})",
                "市值": f"{cap_tier_badge_markdown(cap_val)}  \n{format_market_cap_ntd_b(cap_val)}",
                "產業分類": f"**{s['sector']}**  \n{_safe_md(s['sub_sector'])}",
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
        alt="台股陌生股與冷門股 5 欄精簡研究總表，含市值規模分級與產品、地位＆強項分析",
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
                    cap_val = s.get("market_cap_ntd_b")
                    with st.container(horizontal=True, vertical_alignment="center"):
                        st.markdown(f"### {s['name']} `{s['code']}`")
                        st.markdown(
                            f"{market_badge_markdown(s['market'])} "
                            f"{cap_tier_badge_markdown(cap_val)} "
                            f"`{format_market_cap_ntd_b(cap_val)}`"
                        )

                    st.caption(f"**{s['sector']} › {_safe_md(s['sub_sector'])}**")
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
