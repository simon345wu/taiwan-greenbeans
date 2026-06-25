# 台灣進口生豆資料庫

個人用途的生豆價格追蹤系統，自動從蝦皮、露天等平台爬取資料，並支援手動輸入平行進口商資料。

## 安裝

```bash
pip install -r requirements.txt
```

## 初次設定

```bash
python db.py          # 建立資料庫
```

## 每日使用

```bash
# 立即爬取一次
python scheduler.py --once

# 啟動排程（每天早上 8 點自動執行）
python scheduler.py

# 手動新增平行進口商資料
python scrapers/manual.py

# 查詢
python cli.py search 耶加雪菲
python cli.py suppliers
python cli.py log

# 匯出 CSV
python cli.py export
```

## 新增自訂網站爬蟲

編輯 `scrapers/static_site.py`，在 `SITE_CONFIGS` 加入新的 `SiteConfig`，填入正確的 CSS selector 即可。

## 調整排程與關鍵字

修改 `config.py`：
- `DEFAULT_KEYWORDS` — 搜尋關鍵字清單
- `SCHEDULE_CRON` — 排程（Cron 格式，台北時間）
