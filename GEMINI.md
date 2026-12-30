# 陌生股＆冷門股研究儀表板 — 專案協作規則

當使用者在本專案提供每日想研究的「陌生股／冷門股」清單時，請嚴格遵守以下入庫與寫作規範：

1. **主要市場**：以台股（上市／上櫃／興櫃）為主。
2. **零官話、純硬派事實寫作鐵則（嚴格執行）**：
   - **嚴禁財報官話與空泛廢話**：禁止出現「積極轉型」「分散營運結構」「優化產品組合」「降低單一景氣波動風險」「深耕多年」「具備指標性地位」「展現穩健成長體質」「直接受惠…浪潮」等無資訊量字眼。
   - **禁止重複講同一件事**：畫面只顯示精簡 2 行——`產品`（純名詞列舉賣什麼）與 `地位＆強項`（直接寫市佔率／排名、毛利率／續約率／營收占比等硬數據、關鍵認證如 FDA／NIST／ZTA、大客戶或集團背景）。
   - **有數字寫數字，沒公開市佔就直寫硬實力**，絕不杜撰假市佔數字；每檔兩行加總控制在 **60～95 字內**，讓使用者 3 秒看懂一間公司。
   - **股名保持乾淨**：不在股名後附加「(新)」「(第2次)」等註記。
3. **必備資料欄位**（繁體中文）：
   - `code`、`name`、`market`（上市／上櫃／興櫃）
   - `market_cap_ntd_b`（最新市值，單位：新台幣億元；透過 `niche_stocks.market_cap.fetch_market_caps_batch()` 同步寫入離線備援快照；門檻：大型 ≥ 500 億、中型 100～500 億、小型 < 100 億）
   - `sector`（所屬產業大分類）、`sub_sector`（簡潔細分類）
   - `products`（純名詞列舉賣什麼）
   - `competitive_advantage`（合併呈現之「地位＆強項」硬事實）
   - `industry_position`（短版市佔／定位關鍵字，供搜尋使用）
   - `tags`（2～4 個關鍵字標籤）
4. **重複股票處理規則**：
   - 不可覆蓋既有個人筆記；透過 `niche_stocks.repository.upsert_stocks()` 合併寫入，自動於 `data/backups/` 建立備份、更新 `last_mentioned_date` 與 `mention_count`，並追加動態至 `update_history`。
5. **自動推送同步與公開網址**：
   - 公開分享網址：`https://tony-niche-stocks.streamlit.app/`
   - GitHub 倉庫：`https://github.com/a27055709-source/niche-stocks-dashboard`
   - 新增或更新股票並驗證通過後，直接 `git commit` 並 `git push origin main` 讓公開網站（Streamlit Community Cloud）自動更新。
