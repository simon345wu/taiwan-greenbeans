# Taiwan Green Coffee Bean Database — 專案總結

## 專案目的

個人用台灣咖啡生豆比價資料庫。自動爬取多家台灣生豆供應商的商品資訊（品名、價格、庫存、莊園、海拔、品種、處理法等），存入本機 SQLite，方便跨供應商比較與查詢。

---

## 專案結構

```
taiwan_greenbeans/
├── db.py               # 資料庫初始化、CRUD、查詢
├── collector.py        # 執行所有爬蟲並寫入 DB
├── scheduler.py        # 排程（APScheduler）
├── cli.py              # 命令列查詢介面
├── config.py           # 全域設定（headers、timeout、delay）
├── requirements.txt    # Python 依賴
├── greenbeans.db       # SQLite 資料庫
└── scrapers/
    ├── base.py         # BaseScraper（共用 get()、delay、User-Agent）
    ├── fengjen.py      # 豐潤股份有限公司
    ├── linkingcoffee.py# 聯傑咖啡事業股份有限公司
    ├── wanyucoffee.py  # 萬友咖啡國際有限公司
    ├── harucafe.py     # 守成咖啡 HARU COFFEE
    ├── beansuper.py    # 豆超國際股份有限公司
    ├── bichon.py       # 比熊咖啡坊
    ├── blackgold.py    # 黑金咖啡（JS 渲染）
    ├── coffeejak.py    # 艾加咖國際貿易有限公司
    ├── static_site.py  # 靜態設定供應商通用爬蟲
    └── manual.py       # 手動輸入用
```

---

## 資料庫 Schema

### `beans` — 生豆基本資料
| 欄位 | 說明 |
|------|------|
| `name` | 中文商品名稱（唯一鍵，用於去重） |
| `english_name` | 英文名稱 |
| `origin` | 產地國 |
| `region` | 產區（如耶加雪夫、安地瓜） |
| `farm` | 莊園 / 處理廠（如翡翠莊園、暮魯處理廠） |
| `variety` | 品種（如藝妓、SL28） |
| `process` | 處理法（水洗 / 日曬 / 蜜處理 / 厭氧…） |
| `grade` | 等級（G1、SHB、AA…） |
| `screen_size` | 目數 |
| `altitude` | 海拔（如 1800m） |
| `flavor_notes` | 參考風味 |
| `packaging` | 包裝方式 |
| `crop_year` | 批次年份 |
| `description` | 詳細說明 |

### `listings` — 上架紀錄（歷史追蹤）
每次爬蟲若價格或庫存有變動才新增一筆，保留歷史。
欄位：`bean_id`、`supplier_id`、`price`、`unit`、`stock_status`、`source_url`、`scraped_at`

### `suppliers` — 供應商
欄位：`name`、`type`（大型貿易商 / 小型貿易商）、`website`

### `scrape_log` — 執行日誌
每次爬蟲執行結果（成功筆數、錯誤訊息）。

**Upsert 策略**：`beans` 以 `name` 為唯一鍵，重複時用 `COALESCE` 只更新非空欄位，不覆蓋已有資料。

---

## 供應商爬蟲一覽

| 爬蟲檔案 | 供應商 | 平台 | 資料來源 | 可取得欄位 |
|---------|--------|------|---------|-----------|
| `fengjen.py` | 豐潤股份有限公司 | 自建靜態 HTML | 列表頁 + detail 頁 | 莊園、產區、海拔、品種、等級、處理法、風味、包裝（詢價制） |
| `linkingcoffee.py` | 聯傑咖啡事業股份有限公司 | JSP | 列表頁 + detail 頁 | 價格、庫存、莊園（品名）、海拔、品種、風味（detail 嘗試解析） |
| `wanyucoffee.py` | 萬友咖啡國際有限公司 | Shopline | 列表頁 + detail meta | 價格、庫存、產區、海拔、品種、等級、處理法、莊園（品名）、風味 |
| `harucafe.py` | 守成咖啡 HARU COFFEE | WordPress wpDataTable | 靜態 HTML 表格 | 國家、等級、處理法、規格、庫存（莊園從品名 regex 抽取） |
| `beansuper.py` | 豆超國際股份有限公司 | WACA | 分類頁 + detail 頁 | 莊園、產區、海拔、品種、處理法、等級、目數、產季、包裝、風味（詢價制） |
| `bichon.py` | 比熊咖啡坊 | GogoShop | 分類頁 + detail 頁 | 價格、庫存、莊園（品名 + detail）、海拔、品種、風味、產季 |
| `blackgold.py` | 黑金咖啡 | 自建（JS 渲染） | Playwright + text fallback | 品名、產地（無 detail 頁可抓） |
| `coffeejak.py` | 艾加咖國際貿易有限公司 | WooCommerce | 列表頁 + detail 頁 | 莊園、海拔、品種、風味、產區（全瓜地馬拉精品） |

---

## 莊園（farm）/ 海拔（altitude）解析策略

每家供應商有不同的解析方式：

| 供應商 | farm 來源 | altitude 來源 |
|--------|-----------|---------------|
| 豐潤 | detail 頁文字 `莊園：` | detail 頁文字 `海拔：` |
| 豆超 | detail 頁文字 `莊園：` | detail 頁文字 `海拔：` |
| 萬友 | 品名 regex（`莊園｜處理廠` 等關鍵字） | detail meta description `海拔：` |
| 艾加咖 | detail 頁 `莊園：` | detail 頁 `高度：` / `海拔：` |
| 守成 | **品名直接含莊園名**（如「蕾莉妲莊園」「暮魯處理廠」）regex 抽取 | 無（/finca/ 頁面未爬） |
| 聯傑 | 品名 regex + detail 頁嘗試解析 | detail 頁嘗試解析 |
| 比熊 | 品名 regex + detail 頁嘗試解析 | detail 頁嘗試解析 |
| 黑金 | 無 | 無 |

**品名 regex 通用模式**：`[^\s　，。、]+(?:莊園|處理廠|處理場|合作社)`

---

## 執行方式

```bash
# 執行全部爬蟲
python collector.py

# 只執行指定供應商（除錯用）
python collector.py 豐潤
python collector.py 萬友
python collector.py 艾加咖

# 查詢 CLI
python cli.py
```

---

## 技術重點

- **BaseScraper**：統一 `requests.Session`，隨機 delay（2–5 秒）、retry（3 次）、隨機 User-Agent
- **Shopline 解析（萬友）**：`<a>` 包整個商品卡含價格文字，品名需先切 `NT$` 左側再去除「加入購物車」前綴；meta description 含完整結構化資料
- **Playwright（黑金）**：JS 渲染頁面用 Playwright，有 timeout 則 fallback 到 `<noscript>` 文字解析
- **WAL 模式**：SQLite 開啟 `PRAGMA journal_mode=WAL` 提升並發寫入效能
- **Upsert + COALESCE**：避免後爬的空值覆蓋先爬的有效資料
- **listings 歷史追蹤**：相同價格與庫存不重複寫入，變動才新增，保留完整歷史

---

## 已知限制

| 項目 | 說明 |
|------|------|
| 黑金 | JS 渲染，text fallback 僅能取品名與產地，無 detail 頁 |
| 守成海拔 | `/finca/` 頁面有莊園海拔資料但尚未爬取 |
| 聯傑 / 比熊 detail | 這兩站 detail 頁有時連線慢，graceful fallback 到品名抽取 |
| 價格單位不統一 | 各供應商報價單位不同（整批 / 1kg / g），需人工確認 |

---

## 依賴套件（requirements.txt）

```
requests
beautifulsoup4
lxml
playwright
apscheduler
```

---

*最後更新：2026-06-25*
