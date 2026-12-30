# 陌生股＆冷門股研究儀表板（台股利基標的追蹤庫）

- **公開分享網址**：[https://tony-niche-stocks.streamlit.app/](https://tony-niche-stocks.streamlit.app/)（公開唯讀模式，支援市值自動更新）
- **GitHub 倉庫**：[https://github.com/a27055709-source/niche-stocks-dashboard](https://github.com/a27055709-source/niche-stocks-dashboard)

這是一個可持續累積更新的 **Streamlit 互動式研究儀表板**，專門用來管理每天挖掘到的台股陌生股、冷門股與利基型標的。支援**本機編輯模式**與**雲端公開唯讀模式**自動切換。

## 核心功能

- **完整研究欄位**：股名、代號、市場別（上市／上櫃／興櫃）、產業大分類、產業細分類、供應鏈定位、核心產品、競爭力在哪、公司簡述（2～3 句）、題材標籤、研究狀態、1～5 星等評分、收錄／最近提及日期、累計提及次數、研究備註與更新歷程。
- **雙檢視模式**：支援「表格檢視」（固定代號／股名欄、彩色標籤徽章、外部連結）與「研究卡片檢視」（兩欄式報告卡片）。
- **右側滑出詳情抽屜**：點擊表格或卡片即可展開完整研究內容與 Goodinfo／財報狗／Yahoo 股市／TradingView／玩股網快速連結；本機模式可直接在畫面上修改狀態、星等、標籤與個人備註並自動備份存檔，上線至 Streamlit Community Cloud 時自動切換為**公開唯讀模式**，確保訪客能安心瀏覽但不會誤改資料。
- **產業雷達與分布統計**：以原生 Apache ECharts 呈現產業大分類、細分類排行、題材標籤熱度、研究狀態漏斗與每日收錄趨勢。

## 本機啟動方式

```powershell
cd d:\TonyLiao\MyAI\niche_stocks_dashboard
.\run.ps1
```

若想在本機預覽「公開唯讀模式」的畫面效果：

```powershell
$env:NICHE_STOCKS_READ_ONLY="1"
.\run.ps1
```

## 部署至 Streamlit Community Cloud（免費公開網址）

1. 在 GitHub 建立一個新的 Public Repository（例如 `niche-stocks-dashboard`）。
2. 在本專案目錄推送程式碼到 GitHub（`git push -u origin main`）。
3. 前往 [share.streamlit.io](https://share.streamlit.io/) 登入 GitHub，點選 **Create app** → 選擇該 Repository，Main file path 填 `streamlit_app.py`，按下 **Deploy** 即可獲得公開網址！
4. 以後每天丟新股票清單更新完 `data/stocks.json` 後，只要 `git add data/stocks.json && git commit -m "新增每日研究股" && git push`，線上網站約 10 秒內即會自動更新。
