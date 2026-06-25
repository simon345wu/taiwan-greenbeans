"""
scrapers/harucafe.py — 守成咖啡 HARU COFFEE
https://harucafe.com.tw/stocktw/

WordPress + wpDataTable，靜態 HTML 表格尼現生豆庫存清單
欄位：編號 | 國家 | 等級 | 品名 | 處理法 | 規格 | 庫存
庫存欄：空白 = 有現貨，x = 缺貨/售完
無公開報價，需透過 Line@ 詢價
"""

import re
import logging
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://harucafe.com.tw"
STOCK_URL = BASE_URL + "/stocktw/"

ORIGIN_MAP = {
    "衣索比亞": "衣索比亞", "肯亞": "肯亞", "坦尚尼亞": "坦尚尼亞",
    "葉門":     "葉門",     "烏干達": "烏干達", "盧安達": "盧安達",
    "巴西":     "巴西",     "哥倫比亞": "哥倫比亞", "玻利維亞": "玻利維亞",
    "瓜地馬拉": "瓜地馬拉", "哥斯大黎加": "哥斯大黎加",
    "印尼":     "印尼",     "夏威夷": "夏威夷", "巴拿馬": "巴拿馬",
    "宏都拉斯": "宏都拉斯", "尼加拉瓜": "尼加拉瓜",
}

PROCESS_MAP = {
    "水洗":     "水洗",
    "日曬":     "日曬",
    "蜜處理":   "蜜處理",
    "果汁厭氧蜜": "厭氧蜜處理",
    "厭氧":     "厭氧",
    "半水洗":   "半水洗",
    "濕剝":     "濕剝",
}


class HarucafeScraper(BaseScraper):
    source_name = "守成咖啡"

    def fetch(self, keyword: str = None) -> list[dict]:
        results = []
        try:
            resp = self.get(STOCK_URL)
            soup = BeautifulSoup(resp.text, "lxml")

            table = soup.find("table")
            if not table:
                logger.warning("[守成] 找不到庫存表格，頁面可能改版")
                return []

            rows = table.select("tbody tr")
            if not rows:
                all_rows = table.find_all("tr")
                rows = all_rows[1:] if len(all_rows) > 1 else []

            for row in rows:
                cells = row.find_all("td")
                if len(cells) < 6:
                    continue

                origin_raw = cells[1].get_text(strip=True)
                grade      = cells[2].get_text(strip=True) or None
                name_cell  = cells[3]
                name       = name_cell.get_text(strip=True)
                if not name:
                    continue

                link = name_cell.find("a")
                href = urljoin(BASE_URL, link["href"]) if link and link.get("href") else STOCK_URL

                process_raw = cells[4].get_text(strip=True)
                packaging   = cells[5].get_text(strip=True) or None

                stock_raw = cells[6].get_text(strip=True).lower() if len(cells) > 6 else ""
                stock = "缺貨" if stock_raw.strip() == "x" else "有現貨"

                english_name = None
                en_match = re.search(r"([A-Z][a-zA-Z][a-zA-Z .,\-'/]{4,})", name)
                if en_match:
                    english_name = en_match.group(1).strip()

                farm = None
                farm_m = re.search(r"[^\s　，。、]+(?:莊園|處理廠|處理場|合作社)", name)
                if farm_m:
                    farm = farm_m.group(0)

                results.append({
                    "raw_title":     name,
                    "english_name":  english_name,
                    "price":         None,
                    "unit":          "整批",
                    "stock_status":  stock,
                    "source_url":    href,
                    "supplier_name": "守成咖啡",
                    "supplier_type": "大型貿易商",
                    "origin":        self._extract(origin_raw, ORIGIN_MAP),
                    "process":       self._extract(process_raw, PROCESS_MAP),
                    "grade":         grade,
                    "farm":          farm,
                    "packaging":     packaging,
                })

            logger.info(f"[守成] 共 {len(results)} 筆")

        except Exception as e:
            logger.warning(f"[守成] 爬取失敗：{e}")

        return results

    def _extract(self, text: str, mapping: dict):
        for key, val in mapping.items():
            if key in text:
                return val
        return None
