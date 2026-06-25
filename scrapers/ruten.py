"""
scrapers/ruten.py — 露天拍賣生豆搜尋（HTML 版）

直接抓搜尋結果頁面，不依賴已失效的非官方 API。
"""

import re
import logging
from urllib.parse import quote
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

RUTEN_SEARCH_URL = "https://www.ruten.com.tw/find/?q={}&g=1"


class RutenScraper(BaseScraper):
    source_name = "ruten"

    def fetch(self, keyword: str) -> list[dict]:
        results = []
        url = RUTEN_SEARCH_URL.format(quote(keyword))
        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "lxml")

            # 嘗試多種 selector 應對頁面改版
            items = (soup.select("div.goods-card")
                     or soup.select("li.goods-item")
                     or soup.select(".rt-product-card")
                     or soup.select("[data-testid='product-card']"))

            logger.info(f"[ruten] 找到 {len(items)} 個商品（keyword={keyword}）")

            for el in items[:30]:
                title_el = el.select_one("[class*='title'], [class*='name'], h3, h4")
                if not title_el:
                    title_el = el.find("a")
                price_el = el.select_one("[class*='price']")

                raw_title = title_el.get_text(strip=True) if title_el else ""
                if not raw_title or len(raw_title) < 3:
                    continue

                price = None
                if price_el:
                    m = re.search(r"[\d]+", price_el.get_text().replace(",", ""))
                    price = float(m.group()) if m else None

                href = ""
                link = el.find("a")
                if link:
                    href = link.get("href", "")
                    if href and not href.startswith("http"):
                        href = "https://www.ruten.com.tw" + href

                results.append({
                    "raw_title": raw_title,
                    "price": price,
                    "unit": self._guess_unit(raw_title),
                    "stock_status": "未知",
                    "source_url": href,
                    "supplier_name": "露天賣家",
                    "supplier_type": "小型貿易商",
                    "origin": self._extract_origin(raw_title),
                    "process": self._extract_process(raw_title),
                })

        except Exception as e:
            logger.warning(f"[ruten] 搜尋失敗：{e}")
        return results

    ORIGINS = ["衣索比亞", "哥倫比亞", "巴西", "肯亞", "耶加", "瓜地馬拉",
               "印尼", "巴拿馬", "哥斯大黎加", "宏都拉斯", "盧安達", "蒲隆地"]
    PROCESSES = ["水洗", "日曬", "蜜處理", "厭氧", "雙重", "發酵"]

    def _extract_origin(self, text):
        for o in self.ORIGINS:
            if o in text:
                return o
        return None

    def _extract_process(self, text):
        for p in self.PROCESSES:
            if p in text:
                return p
        return None

    def _guess_unit(self, text):
        if "100g" in text:
            return "100g"
        if "磅" in text or "lb" in text.lower():
            return "lb"
        return "kg"
