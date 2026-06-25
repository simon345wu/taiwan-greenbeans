"""
scrapers/static_site.py — 靜態網頁爬蟲範本

用於大型貿易商自建網站（靜態 HTML）。
每個網站設定一個 SiteConfig，可快速新增。
"""

import re
import logging
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)


class SiteConfig:
    """
    描述一個目標網站的爬蟲規則。
    請依實際 HTML 結構調整 CSS selector。
    """
    def __init__(
        self,
        name: str,
        supplier_type: str,
        search_url_template: str,      # {} 會被關鍵字替換
        item_selector: str,            # 商品卡片
        title_selector: str,
        price_selector: str,
        url_selector: str,
        stock_selector: str = None,
        price_regex: str = r"[\d,]+",  # 從文字抓數字
        base_url: str = "",
    ):
        self.name = name
        self.supplier_type = supplier_type
        self.search_url_template = search_url_template
        self.item_selector = item_selector
        self.title_selector = title_selector
        self.price_selector = price_selector
        self.url_selector = url_selector
        self.stock_selector = stock_selector
        self.price_regex = price_regex
        self.base_url = base_url


# ── 貿易商設定（需自行確認網址與 selector）──────────────
#
# 新增方式：
#   1. 用瀏覽器開啟貿易商網站的搜尋結果頁
#   2. F12 → 找商品卡片的 CSS class
#   3. 照以下格式填入即可
#
# 已確認可用的台灣生豆貿易商（selector 待補）：
#   - 甜蜜蜜咖啡: https://www.sweetcoffee.com.tw
#   - 大隱咖啡:   依實際網址
#   - 其他:       請自行調查
#
SITE_CONFIGS = [
    # 範例（取消註解並填入正確 selector 後即可啟用）：
    # SiteConfig(
    #     name="甜蜜蜜咖啡",
    #     supplier_type="大型貿易商",
    #     search_url_template="https://www.sweetcoffee.com.tw/search?q={}",
    #     item_selector=".product-item",
    #     title_selector=".product-title",
    #     price_selector=".price",
    #     url_selector="a",
    #     base_url="https://www.sweetcoffee.com.tw",
    # ),
]


class StaticSiteScraper(BaseScraper):
    source_name = "static_site"

    def __init__(self, config: SiteConfig, **kwargs):
        super().__init__(**kwargs)
        self.config = config
        self.source_name = config.name

    def fetch(self, keyword: str) -> list[dict]:
        results = []
        url = self.config.search_url_template.format(keyword)
        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "html.parser")
            items = soup.select(self.config.item_selector)
            logger.info(f"[{self.config.name}] 找到 {len(items)} 個商品元素")

            for el in items:
                title_el = el.select_one(self.config.title_selector)
                price_el = el.select_one(self.config.price_selector)
                url_el = el.select_one(self.config.url_selector)
                stock_el = el.select_one(self.config.stock_selector) if self.config.stock_selector else None

                raw_title = title_el.get_text(strip=True) if title_el else ""
                if not raw_title:
                    continue

                # 解析價格
                price = None
                if price_el:
                    price_text = price_el.get_text(strip=True)
                    m = re.search(self.config.price_regex, price_text.replace(",", ""))
                    price = float(m.group()) if m else None

                # 解析 URL
                href = url_el.get("href", "") if url_el else ""
                if href and not href.startswith("http"):
                    href = self.config.base_url + href

                # 庫存
                stock_text = stock_el.get_text(strip=True) if stock_el else ""
                stock_status = "缺貨" if "缺貨" in stock_text or "sold out" in stock_text.lower() else "現貨"

                results.append({
                    "raw_title": raw_title,
                    "price": price,
                    "unit": "kg",
                    "stock_status": stock_status,
                    "source_url": href,
                    "supplier_name": self.config.name,
                    "supplier_type": self.config.supplier_type,
                    "origin": None,
                    "process": None,
                })
        except Exception as e:
            logger.warning(f"[{self.config.name}] 爬蟲失敗：{e}")
        return results
