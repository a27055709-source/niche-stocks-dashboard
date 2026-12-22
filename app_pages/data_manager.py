"""資料管理與匯出頁：手動快速新增個股、完整匯出 CSV/JSON 與自動備份紀錄檢視。"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from niche_stocks.models import (
    DEFAULT_SECTORS,
    MARKET_OPTIONS,
    STATUS_OPTIONS,
    normalize_tags,
    today_str,
)
from niche_stocks.repository import (
    STOCKS_FILE,
    dataframe_to_csv_bytes,
    list_backups,
    upsert_stocks,
)
from niche_stocks.ui_helpers import AppContext, invalidate_data_cache, render_card_header

ctx: AppContext = st.session_state["_app_ctx"]
all_stocks = ctx.all_stocks
read_only = ctx.read_only

if read_only:
    st.title("匯出與資料說明", anchor=False)
    st.caption("目前網站為公開唯讀模式，訪客可自由下載完整研究清單（CSV／JSON）或參閱本庫維護說明。")

    col_exp, col_info = st.columns([2, 3], gap="medium")
    with col_exp:
        with st.container(border=True, height="stretch"):
            render_card_header("匯出完整研究庫", "隨時下載至 Excel 或本地研究工具檢視")
            today = today_str()
            st.download_button(
                f"下載完整 CSV（{len(all_stocks)} 檔，Excel 相容）",
                data=dataframe_to_csv_bytes(all_stocks),
                file_name=f"niche_stocks_all_{today}.csv",
                mime="text/csv",
                icon=":material/table_chart:",
                width="stretch",
                key="btn_dl_all_csv_ro",
            )
            raw_json_bytes = (
                STOCKS_FILE.read_text(encoding="utf-8").encode("utf-8")
                if STOCKS_FILE.exists()
                else json.dumps({"stocks": all_stocks}, ensure_ascii=False, indent=2).encode("utf-8")
            )
            st.download_button(
                "下載完整原始 JSON（含更新歷程）",
                data=raw_json_bytes,
                file_name=f"stocks_backup_{today}.json",
                mime="application/json",
                icon=":material/data_object:",
                width="stretch",
                key="btn_dl_all_json_ro",
            )

    with col_info:
        with st.container(border=True, height="stretch"):
            render_card_header("關於台股陌生股＆冷門股研究庫", "資料維護與更新說明")
            st.markdown(
                "- **資料性質**：本儀表板整理台股陌生股、冷門股與利基型產業標的之公司簡述、核心產品、競爭力與供應鏈定位。\n"
                "- **公開唯讀保護**：為確保研究內容一致，線上網站不開放訪客直接修改；資料由維護者持續研究更新並同步發布。\n"
                "- **投資提醒**：站內資訊僅供產業與個股研究交流紀錄之用，不構成任何投資買賣建議。"
            )
            st.caption(f"目前收錄：{len(all_stocks)} 檔 ｜ 最後更新：{ctx.updated_at}")
    st.stop()

st.title("資料管理與匯出", anchor=False)
st.caption("除了每天把清單交給我自動查資料入庫，你也可以在這裡手動新增單檔個股、匯出報表或檢視自動備份檔。")

# 上半部：手動快速新增單檔股票
with st.container(border=True):
    render_card_header(
        "手動新增或補充單檔股票",
        "若代號已存在，系統會自動套用「保留舊筆記＋更新最近提及日期＋追加更新動態」的安全合併規則。",
    )
    with st.form("manual_add_stock_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns([1.2, 1.5, 1.1, 1.5])
        with c1:
            in_code = st.text_input("股票代號 *", placeholder="例如 4583")
        with c2:
            in_name = st.text_input("股名 *", placeholder="例如 台灣精銳")
        with c3:
            in_market = st.selectbox("市場別", MARKET_OPTIONS, index=0)
        with c4:
            in_status = st.selectbox("初始研究狀態", STATUS_OPTIONS, index=0)

        c5, c6, c7 = st.columns(3)
        with c5:
            in_sector = st.selectbox("所屬產業大分類", DEFAULT_SECTORS, index=0)
        with c6:
            in_sub_sector = st.text_input("產業細分類 *", placeholder="例如 精密行星減速機")
        with c7:
            in_role = st.text_input("供應鏈定位", placeholder="例如 中游關鍵傳動零組件")

        in_position = st.text_area(
            "產業地位（市佔／排名或利基定位）*",
            height=70,
            placeholder="例如：台灣銀行業金融憑證安控市佔逾 90% 第一大供應商...",
        )
        in_moat = st.text_area(
            "主要競爭力在哪 *",
            height=80,
            placeholder="說明護城河、市佔率、認證門檻或技術領先處...",
        )
        in_products = st.text_area(
            "核心產品是什麼 *",
            height=80,
            placeholder="列出主要產品線與應用領域...",
        )
        in_summary = st.text_area(
            "公司簡述（2～3 句）*",
            height=80,
            placeholder="用兩三句話快速說明這間公司在做什麼、市場定位為何...",
        )

        c8, c9 = st.columns([3, 1.5], vertical_alignment="bottom")
        with c8:
            in_tags = st.text_input(
                "題材／關鍵字標籤（以逗號或頓號分隔）",
                placeholder="例如 隱形冠軍、高毛利利基、半導體設備",
            )
        with c9:
            st.markdown("**研究星等（選填）**")
            in_stars = st.feedback("stars", key="manual_add_stars")

        in_notes = st.text_area(
            "個人研究備註（選填）",
            height=70,
            placeholder="記錄你發現這檔股票的原因或待追問題...",
        )
        in_update_note = st.text_input(
            "若為已收錄股票，本次補充動態說明（選填）",
            placeholder="例如：新增客戶認證進展觀察",
        )

        add_submitted = st.form_submit_button(
            "新增／安全合併至本地資料庫",
            icon=":material/add_circle:",
            type="primary",
        )

    if add_submitted:
        missing = [
            label
            for label, val in [
                ("股票代號", in_code),
                ("股名", in_name),
                ("產業細分類", in_sub_sector),
                ("產業地位", in_position),
                ("主要競爭力在哪", in_moat),
                ("核心產品", in_products),
                ("公司簡述", in_summary),
            ]
            if not val.strip()
        ]
        if missing:
            st.error(
                f"請補齊以下必填欄位：{'、'.join(missing)}",
                title="欄位未完整填寫",
                icon=":material/error:",
            )
        else:
            rating_val = (in_stars + 1) if in_stars is not None else 0
            result = upsert_stocks(
                [
                    {
                        "code": in_code.strip().upper(),
                        "name": in_name.strip(),
                        "market": in_market,
                        "sector": in_sector,
                        "sub_sector": in_sub_sector.strip(),
                        "supply_chain_role": in_role.strip(),
                        "industry_position": in_position.strip(),
                        "summary": in_summary.strip(),
                        "products": in_products.strip(),
                        "competitive_advantage": in_moat.strip(),
                        "tags": normalize_tags(in_tags),
                        "status": in_status,
                        "rating": rating_val,
                        "notes": in_notes.strip(),
                        "update_note": in_update_note.strip() or "手動於儀表板建檔／更新",
                        "is_demo": False,
                    }
                ]
            )
            invalidate_data_cache()
            if result["added"]:
                st.success(f"已成功新增：{', '.join(result['added'])}（已自動建立更新前備份）", icon=":material/check_circle:")
            else:
                st.success(
                    f"已安全合併既有標的：{', '.join(result['updated'])}（原筆記已完整保留並更新提及日期）",
                    icon=":material/check_circle:",
                )
            st.rerun()

# 下半部：匯出與備份紀錄
col_exp, col_bak = st.columns([2, 3], gap="medium")

with col_exp:
    with st.container(border=True, height="stretch"):
        render_card_header("匯出完整研究庫", "隨時備份或轉入 Excel / 其他工具使用")
        today = today_str()
        st.download_button(
            f"下載完整 CSV（{len(all_stocks)} 檔，Excel 相容）",
            data=dataframe_to_csv_bytes(all_stocks),
            file_name=f"niche_stocks_all_{today}.csv",
            mime="text/csv",
            icon=":material/table_chart:",
            width="stretch",
            key="btn_dl_all_csv",
        )
        raw_json_bytes = (
            STOCKS_FILE.read_text(encoding="utf-8").encode("utf-8")
            if STOCKS_FILE.exists()
            else json.dumps({"stocks": all_stocks}, ensure_ascii=False, indent=2).encode("utf-8")
        )
        st.download_button(
            "下載完整原始 JSON（含更新歷程）",
            data=raw_json_bytes,
            file_name=f"stocks_backup_{today}.json",
            mime="application/json",
            icon=":material/data_object:",
            width="stretch",
            key="btn_dl_all_json",
        )
        st.divider()
        st.markdown("**每日清單協作提示**")
        st.caption(
            "之後你每天找到陌生股，只需要直接跟我說：\n"
            "「今天想研究：xxxx、yyyy、zzzz」\n"
            "我就會自動整理 7 大研究欄位、標籤與供應鏈定位，安全寫入 `data/stocks.json` 並自動備份。"
        )

with col_bak:
    with st.container(border=True, height="stretch"):
        backups = list_backups()
        render_card_header(
            f"本地自動備份紀錄（共 {len(backups)} 份）",
            "每次你在畫面上儲存編輯或透過腳本批次更新前，都會自動保留一份時間戳備份於 `data/backups/`。",
        )
        if not backups:
            st.caption("目前尚未產生歷史備份；一旦你執行第一次編輯或更新，就會自動建立備份檔案。")
        else:
            bak_df = pd.DataFrame(backups)[["檔名", "建立時間", "檔案大小 (KB)"]]
            st.dataframe(
                bak_df,
                hide_index=True,
                height=260,
                alt="本地 JSON 資料庫自動備份檔案列表",
            )
