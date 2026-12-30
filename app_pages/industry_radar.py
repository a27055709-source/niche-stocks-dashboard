"""產業雷達與分布統計頁（全採用原生 st.echarts_chart 視覺化，含市值規模分布）。"""

from __future__ import annotations

from collections import Counter

import pandas as pd
import streamlit as st

from niche_stocks.market_cap import CAP_TIER_OPTIONS, classify_market_cap
from niche_stocks.ui_helpers import AppContext, render_card_header

ctx: AppContext = st.session_state["_app_ctx"]
stocks = ctx.filtered_stocks

st.title("產業雷達與分布統計", anchor=False)
st.caption(f"篩選範圍：{ctx.active_filter_summary}（共分析 {len(stocks)} 檔股票）")

if not stocks:
    st.warning(
        "目前篩選結果為 0 檔，請調整側邊欄篩選條件後再檢視統計圖表。",
        title="暫無可視覺化資料",
        icon=":material/analytics:",
    )
    st.stop()

# 統計計算
sector_counts = Counter(s["sector"] for s in stocks)
sector_df = pd.DataFrame(
    sorted(sector_counts.items(), key=lambda kv: kv[1], reverse=True),
    columns=["產業大分類", "檔數"],
)
top_sector = sector_df.iloc[0]["產業大分類"]
top_sector_cnt = int(sector_df.iloc[0]["檔數"])

cap_counts = Counter(classify_market_cap(s.get("market_cap_ntd_b")) for s in stocks)
cap_order = [*CAP_TIER_OPTIONS, "待更新"]
cap_df = pd.DataFrame(
    [(tier, cap_counts.get(tier, 0)) for tier in cap_order if cap_counts.get(tier, 0) > 0],
    columns=["市值規模", "檔數"],
)

sub_sector_counts = Counter(f"{s['sector']} / {s['sub_sector']}" for s in stocks)
sub_sector_df = pd.DataFrame(
    sorted(sub_sector_counts.items(), key=lambda kv: kv[1], reverse=False)[-12:],
    columns=["產業細分類", "檔數"],
)

tag_counts = Counter(tag for s in stocks for tag in s["tags"])
top_tags_df = pd.DataFrame(
    sorted(tag_counts.items(), key=lambda kv: kv[1], reverse=False)[-12:],
    columns=["題材標籤", "出現次數"],
)

# 第一列：產業大分類分布 + 市值規模分布
col_left, col_right = st.columns([3, 2], gap="medium")
row1_height = max(260, 64 + 38 * len(sector_df))

with col_left:
    with st.container(border=True):
        render_card_header(
            "產業大分類分布",
            f"目前最多標的集中於「{top_sector}」（{top_sector_cnt} 檔）",
        )
        sector_bar_df = sector_df.iloc[::-1].reset_index(drop=True)
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "grid": {"left": "3%", "right": "12%", "top": 12, "bottom": 12, "containLabel": True},
                "dataset": {"source": sector_bar_df},
                "xAxis": {"type": "value", "minInterval": 1},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "name": "收錄檔數",
                        "encode": {"x": "檔數", "y": "產業大分類"},
                        "label": {"show": True, "position": "right", "formatter": "{@檔數} 檔"},
                    }
                ],
            },
            height=row1_height,
            alt=f"各產業大分類收錄檔數分布，以{top_sector}最多（{top_sector_cnt} 檔）",
        )

with col_right:
    with st.container(border=True):
        render_card_header(
            "市值規模分布（大／中／小型股）",
            "大型 ≥ 500 億｜中型 100～500 億｜小型 < 100 億",
        )
        st.echarts_chart(
            {
                "tooltip": {"trigger": "item", "formatter": "{b}：{c} 檔 ({d}%)"},
                "legend": {"bottom": 0},
                "dataset": {"source": cap_df},
                "series": [
                    {
                        "type": "pie",
                        "radius": ["45%", "72%"],
                        "center": ["50%", "45%"],
                        "encode": {"itemName": "市值規模", "value": "檔數"},
                        "label": {"formatter": "{b}\n{c} 檔 ({d}%)"},
                    }
                ],
            },
            height=row1_height,
            alt="大型股、中型股與小型股檔數占比分布環圈圖",
        )

# 第二列：產業細分類分布 + 題材標籤熱度
col_sub, col_tag = st.columns(2, gap="medium")
row2_height = max(280, 64 + 30 * max(len(sub_sector_df), len(top_tags_df), 1))

with col_sub:
    with st.container(border=True):
        render_card_header("產業細分類分布（Top 12）", "聚焦觀察最常挖掘到的利基細分賽道")
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "grid": {"left": "3%", "right": "12%", "top": 12, "bottom": 12, "containLabel": True},
                "dataset": {"source": sub_sector_df},
                "xAxis": {"type": "value", "minInterval": 1},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "name": "檔數",
                        "encode": {"x": "檔數", "y": "產業細分類"},
                        "label": {"show": True, "position": "right", "formatter": "{@檔數}"},
                    }
                ],
            },
            height=row2_height,
            alt="產業細分類收錄檔數排行，呈現最常研究的利基次領域",
        )

with col_tag:
    with st.container(border=True):
        render_card_header("題材／關鍵字標籤熱度（Top 12）", "檢視研究庫的核心題材交集")
        if top_tags_df.empty:
            st.caption("目前篩選標的尚未設定題材標籤。")
        else:
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                    "grid": {"left": "3%", "right": "12%", "top": 12, "bottom": 12, "containLabel": True},
                    "dataset": {"source": top_tags_df},
                    "xAxis": {"type": "value", "minInterval": 1},
                    "yAxis": {"type": "category"},
                    "series": [
                        {
                            "type": "bar",
                            "name": "出現次數",
                            "encode": {"x": "出現次數", "y": "題材標籤"},
                            "label": {"show": True, "position": "right", "formatter": "{@出現次數}"},
                        }
                    ],
                },
                height=row2_height,
                alt="題材與關鍵字標籤出現次數排行",
            )

# 第三列：每日收錄與累計追蹤趨勢
with st.container(border=True):
    render_card_header("每日收錄與累計追蹤趨勢", "追蹤每日新挖掘的陌生股數量與知識庫累積曲線")
    added_counts = Counter(s["added_date"] for s in stocks)
    sorted_dates = sorted(added_counts.keys())
    cumulative = 0
    timeline_rows = []
    for dt in sorted_dates:
        daily = added_counts[dt]
        cumulative += daily
        timeline_rows.append({"日期": dt, "當日新增": daily, "累計收錄": cumulative})
    timeline_df = pd.DataFrame(timeline_rows)

    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "legend": {"top": 0},
            "grid": {"left": "4%", "right": "4%", "top": 36, "bottom": 24, "containLabel": True},
            "dataset": {"source": timeline_df},
            "xAxis": {"type": "category"},
            "yAxis": [
                {"type": "value", "name": "當日新增", "minInterval": 1},
                {"type": "value", "name": "累計檔數", "minInterval": 1},
            ],
            "series": [
                {
                    "type": "bar",
                    "name": "當日新增",
                    "yAxisIndex": 0,
                    "encode": {"x": "日期", "y": "當日新增"},
                },
                {
                    "type": "line",
                    "name": "累計收錄",
                    "yAxisIndex": 1,
                    "smooth": True,
                    "encode": {"x": "日期", "y": "累計收錄"},
                },
            ],
        },
        height=280,
        alt="每日新增陌生股與累計研究庫檔數變化趨勢",
    )
