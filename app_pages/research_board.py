"""主頁：陌生股＆冷門股研究總表、研究卡片視圖與單檔即時編輯抽屜。"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from niche_stocks.models import build_external_links, format_stars, today_str
from niche_stocks.repository import dataframe_to_csv_bytes
from niche_stocks.ui_helpers import (
    AppContext,
    market_badge_markdown,
    open_stock_drawer,
    status_badge_markdown,
)

ctx: AppContext = st.session_state["_app_ctx"]
all_stocks = ctx.all_stocks
filtered_stocks = ctx.filtered_stocks
read_only = ctx.read_only
all_tags = sorted({tag for s in all_stocks for tag in s["tags"]})

# 頁首標題與檢視模式切換
with st.container(horizontal=True, vertical_alignment="center"):
    st.title("陌生股＆冷門股研究總表", anchor=False)
    view_mode = st.segmented_control(
        "檢視模式",
        ["表格檢視", "研究卡片"],
        default="表格檢視",
        required=True,
        label_visibility="collapsed",
        key="board_view_mode",
    )

st.caption(f"篩選範圍：{ctx.active_filter_summary}")

# 若目前包含示範資料，顯示親切提示（不干擾閱讀）
demo_count = sum(1 for s in all_stocks if s["is_demo"])
if demo_count > 0:
    st.info(
        f"目前資料庫內含 {demo_count} 檔示範台股利基標的，方便你體驗篩選、研究卡片與即時編輯存檔流程。"
        "驗收滿意後，只要提供你的第一批股票清單給我，就能幫你清除示範資料並建立你的專屬研究庫。",
        title="目前為示範預覽資料",
        icon=":material/science:",
    )

# 頂部 KPI 卡片列（使用 st.grid 保持四張等寬等高）
today = today_str()
week_ago = (date.today() - timedelta(days=7)).isoformat()
recent_count = sum(1 for s in filtered_stocks if s["last_mentioned_date"] >= week_ago)
today_count = sum(1 for s in filtered_stocks if s["last_mentioned_date"] == today)
focus_count = sum(1 for s in filtered_stocks if s["status"] in {"深入研究", "追蹤中"})
sector_count = len({s["sector"] for s in filtered_stocks})
sub_sector_count = len({s["sub_sector"] for s in filtered_stocks})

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
        "近 7 日提及／更新",
        f"{recent_count} 檔",
        delta=f"今日 {today_count} 檔",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "深入研究／追蹤中",
        f"{focus_count} 檔",
        delta=f"占比 {(focus_count / len(filtered_stocks) * 100):.0f}%" if filtered_stocks else "占比 0%",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "涵蓋產業領域",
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

# 快速工具列：排序與匯出目前篩選結果
with st.container(horizontal=True, vertical_alignment="bottom"):
    sort_by = st.selectbox(
        "排序方式",
        [
            "最近提及日期（新→舊）",
            "初次收錄日期（新→舊）",
            "研究星等（高→低）",
            "股票代號（小→大）",
            "產業大分類",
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
if sort_by == "最近提及日期（新→舊）":
    sorted_stocks.sort(key=lambda s: (s["last_mentioned_date"], s["added_date"], s["code"]), reverse=True)
elif sort_by == "初次收錄日期（新→舊）":
    sorted_stocks.sort(key=lambda s: (s["added_date"], s["code"]), reverse=True)
elif sort_by == "研究星等（高→低）":
    sorted_stocks.sort(key=lambda s: (s["rating"], s["last_mentioned_date"]), reverse=True)
elif sort_by == "股票代號（小→大）":
    sorted_stocks.sort(key=lambda s: s["code"])
elif sort_by == "產業大分類":
    sorted_stocks.sort(key=lambda s: (s["sector"], s["sub_sector"], s["code"]))

# 用於判斷本輪是否要開啟右側抽屜
drawer_target_code: str | None = None

if view_mode == "表格檢視":
    with st.container(border=True):
        action_label = ":material/visibility: 檢視詳情" if read_only else ":material/edit_note: 檢視／編輯"
        st.caption(
            "點擊任一列最左側的「檢視詳情」按鈕，即可滑出右側研究抽屜，閱讀完整產品、競爭力與外部連結。"
            if read_only
            else "點擊任一列最左側的「檢視／編輯」按鈕，即可滑出右側研究詳情抽屜，閱讀完整產品與競爭力、開啟外部連結並即時編輯狀態與筆記。"
        )
        table_rows = []
        for s in sorted_stocks:
            links = build_external_links(s["code"], s["market"])
            table_rows.append(
                {
                    "操作": action_label,
                    "代號": s["code"],
                    "股名": s["name"],
                    "產業大分類": s["sector"],
                    "細分類": s["sub_sector"],
                    "產業地位": s["industry_position"],
                    "主要競爭力在哪": s["competitive_advantage"],
                    "核心產品": s["products"],
                    "公司簡述": s["summary"],
                    "市場": s["market"],
                    "供應鏈定位": s["supply_chain_role"],
                    "題材標籤": s["tags"],
                    "研究狀態": s["status"],
                    "星等": format_stars(s["rating"]),
                    "最近提及": s["last_mentioned_date"],
                    "提及次": s["mention_count"],
                    "Goodinfo": links["Goodinfo"],
                    "財報狗": links["財報狗"],
                }
            )
        display_df = pd.DataFrame(table_rows)

        st.dataframe(
            display_df,
            hide_index=True,
            row_height=92,
            height=min(760, 52 + len(display_df) * 94),
            alt="符合篩選條件的台股陌生股與冷門股研究總表，含產業地位與主要競爭力分析",
            column_config={
                "操作": st.column_config.ButtonColumn(
                    "詳情",
                    key="stock_row_action",
                    type="secondary",
                    pinned=True,
                    width="small",
                ),
                "代號": st.column_config.TextColumn("代號", pinned=True, width="small"),
                "股名": st.column_config.TextColumn("股名", pinned=True, width="small"),
                "產業大分類": st.column_config.TextColumn("產業大分類", width="small"),
                "細分類": st.column_config.TextColumn("細分類", width="medium"),
                "產業地位": st.column_config.TextColumn("產業地位", width="large"),
                "主要競爭力在哪": st.column_config.TextColumn("主要競爭力在哪", width="large"),
                "核心產品": st.column_config.TextColumn("核心產品", width="large"),
                "公司簡述": st.column_config.TextColumn("公司簡述", width="large"),
                "市場": st.column_config.TextColumn("市場", width="small"),
                "供應鏈定位": st.column_config.TextColumn("供應鏈定位", width="medium"),
                "題材標籤": st.column_config.MultiselectColumn(
                    "題材標籤",
                    options=all_tags,
                    color="auto",
                    width="medium",
                ),
                "研究狀態": st.column_config.TextColumn("研究狀態", width="small"),
                "星等": st.column_config.TextColumn("星等", width="small"),
                "最近提及": st.column_config.TextColumn("最近提及", width="small"),
                "提及次": st.column_config.NumberColumn("提及次", format="%d 次", width="small"),
                "Goodinfo": st.column_config.LinkColumn("Goodinfo", display_text="Goodinfo", width="small"),
                "財報狗": st.column_config.LinkColumn("財報狗", display_text="財報狗", width="small"),
            },
        )

        # ButtonColumn 點擊狀態僅存在於本次 rerun，立即捕捉並呼叫右側抽屜
        row_click = st.session_state.get("stock_row_action")
        if row_click is not None:
            clicked_idx = int(row_click.row)
            if 0 <= clicked_idx < len(display_df):
                drawer_target_code = str(display_df.iloc[clicked_idx]["代號"])

    # 表格下方提供快速下拉選擇開啟詳情（方便鍵盤與行動裝置操作）
    with st.container(horizontal=True, vertical_alignment="bottom"):
        quick_options = [f"{s['code']} {s['name']}（{s['sector']} / {s['sub_sector']}）" for s in sorted_stocks]
        picked_label = st.selectbox(
            "快速選擇個股開啟研究詳情" if read_only else "快速選擇個股開啟詳情與筆記編輯",
            options=quick_options,
            key="quick_pick_stock",
        )
        if st.button(
            "開啟研究抽屜",
            icon=":material/open_in_new:",
            type="primary",
            key="btn_open_quick_drawer",
        ):
            picked_idx = quick_options.index(picked_label)
            drawer_target_code = sorted_stocks[picked_idx]["code"]

else:
    # 研究卡片視圖：兩欄式研究報告卡片，適合直接閱讀長段文字
    for row_start in range(0, len(sorted_stocks), 2):
        row_items = sorted_stocks[row_start : row_start + 2]
        cols = st.columns(2, gap="medium")
        for col, s in zip(cols, row_items):
            with col:
                with st.container(border=True, height="stretch"):
                    with st.container(horizontal=True, vertical_alignment="center"):
                        st.markdown(f"### {s['name']} `{s['code']}`")
                        st.markdown(f"{market_badge_markdown(s['market'])} {status_badge_markdown(s['status'])}")

                    st.caption(
                        f"**{s['sector']} › {s['sub_sector']}**  ｜  "
                        f"{s['supply_chain_role'] or '未填寫供應鏈定位'}  ｜  "
                        f"{format_stars(s['rating'])}"
                    )

                    st.markdown(f"**產業地位**：{s['industry_position'] or '尚未填寫'}")
                    st.markdown(f"**主要競爭力在哪**：{s['competitive_advantage']}")
                    st.markdown(f"**核心產品**：{s['products']}")
                    st.markdown(f"**公司簡述**：{s['summary']}")

                    if s["tags"]:
                        st.markdown(" ".join(f":blue-badge[{tag}]" for tag in s["tags"]))

                    if s["notes"]:
                        st.caption(f"研究備註：{s['notes']}")

                    st.divider()
                    links = build_external_links(s["code"], s["market"])
                    with st.container(horizontal=True, vertical_alignment="center"):
                        if st.button(
                            "檢視詳情" if read_only else "詳情與編輯筆記",
                            icon=":material/visibility:" if read_only else ":material/edit_note:",
                            type="primary",
                            key=f"card_edit_{s['code']}",
                        ):
                            drawer_target_code = s["code"]
                        st.link_button("Goodinfo", links["Goodinfo"], icon=":material/open_in_new:")
                        st.link_button("財報狗", links["財報狗"], icon=":material/open_in_new:")
                        st.link_button("TradingView", links["TradingView"], icon=":material/open_in_new:")

                    st.caption(
                        f"初次收錄：{s['added_date']} ｜ 最近提及：{s['last_mentioned_date']}（累計 {s['mention_count']} 次）"
                    )

if drawer_target_code:
    open_stock_drawer(drawer_target_code, all_tags, read_only=read_only)
