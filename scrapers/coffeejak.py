"""
scrapers/coffeejak.py — 艾加咖國際貿易有限公司
https://coffeejaktw.com/

WooCommerce 平台，專門銷售瓜地馬拉精品生豆（莊園直營）。
生豆分類：/product-category/unroasted/，共 67 款，12 個/頁，分 6 頁。

Detail 頁 description 區塊含結構化文字，例如：
  莊園：MONTE DAVID莊園
  高度：1800m（SHB)
  品種：瓜芭豆(Guapa) 水洗
  風味：水果茶, 巧克力...
"""

import re
import logging
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL  = "https://coffeejaktw.com"
START_URL = BASE_URL + "/product-category/unroasted/"

# ── 處理法（先比對較長/較具體的） ─────────────────────────────────────────
PROCESS_MAP = {
    "厭氧慢乾": "厭氧",
    "低溫日曬": "日曬",
    "厭氧":    "厭氧",
    "水洗":    "水洗",  "washed":  "水洗",
    "日曬":    "日曬",  "natural": "日曬",
    "花蜜":    "蜜處理",
    "粉紅蜜":  "蜜處理",
    "黃蜜":    "蜜處理",
    "紅蜜":    "蜜處理",
    "蜜處理":  "蜜處理", "honey":  "蜜處理",
}

# 瓜地馬拉各產區
REGION_MAP = {
    "安地瓜":    "安地瓜",
    "安提瓜":    "安地瓜",
    "薇薇特南果": "薇薇特南果",
    "微微特南果": "薇薇特南果",
    "法拉漢尼斯": "法拉漢尼斯",
    "新東方":    "新東方",
    "亞特提蘭":  "阿蒂特蘭湖",
    "阿蒂特蘭湖": "阿蒂特蘭湖",
    "科班":      "科班",
    "聖馬可":    "聖馬可",
}

# Detail 頁 description 的 regex（依序嘗試，取第一個命中）
DETAIL_PATTERNS = {
    "farm":         r"莊園\s*[：:.]\s*([^\n\r.（(]+)",
    "altitude":     r"(?:高度|海拔)\s*[：:.]\s*([^\n\r.（(SH]+)",
    "variety":      r"品種\s*[：:.]\s*([^\n\r.]+)",
    "flavor_notes": r"風味\s*[：:.]\s*([^\n\r]+)",
}


class CoffeeJakScraper(BaseScraper):
    source_name = "艾加咖國際貿易"

    def fetch(self, keyword: str = None) -> list[dict]:
        all_results = []
        seen_urls: set[str] = set()
        url = START_URL
        page = 1

        while url:
            try:
                resp = self.get(url)
                soup = BeautifulSoup(resp.text, "lxml")

                items = soup.select("li.product")
                if not items:
                    logger.warning(f"[艾加咖] 第 {page} 頁找不到 li.product，停止")
                    break

                new_count = 0
                for item in items:
                    # ── 產品連結 ──────────────────────────────────────────
                    a_tag = item.select_one(
                        "a.woocommerce-loop-product__link, "
                        "a[href*='/product/']"
                    )
                    if not a_tag:
                        continue
                    href = urljoin(BASE_URL, a_tag["href"])
                    if href in seen_urls:
                        continue
                    seen_urls.add(href)

                    # ── 商品名稱 ──────────────────────────────────────────
                    h2 = item.select_one("h2")
                    name = h2.get_text(strip=True) if h2 else a_tag.get_text(strip=True)
                    if not name:
                        continue

                    # ── 價格：促銷取 <ins>，範圍價取最低值 ──────────────
                    price = None
                    ins_tag = item.select_one("ins")
                    price_text = ins_tag.get_text() if ins_tag else item.get_text()
                    m = re.search(r"NT\$\s*([\d,]+)", price_text)
                    if m:
                        price = float(m.group(1).replace(",", ""))

                    # ── 庫存 ──────────────────────────────────────────────
                    item_text = item.get_text()
                    stock = "缺貨" if "暫無庫存" in item_text else "有現貨"

                    # ── 從分類頁可知的資訊 ────────────────────────────────
                    region  = self._extract(name, REGION_MAP)
                    process = self._extract(name, PROCESS_MAP)

                    # ── 抓 detail 頁取得莊園 / 海拔 / 品種 / 風味 ─────────
                    detail = self._fetch_detail(href)

                    all_results.append({
                        "raw_title":     name,
                        "price":         price,
                        "unit":          "kg",
                        "stock_status":  stock,
                        "source_url":    href,
                        "supplier_name": "艾加咖國際貿易有限公司",
                        "supplier_type": "小型貿易商",
                        "origin":        "瓜地馬拉",
                        "region":        detail.get("region") or region,
                        "process":       detail.get("process") or process,
                        "farm":          detail.get("farm"),
                        "altitude":      detail.get("altitude"),
                        "variety":       detail.get("variety"),
                        "flavor_notes":  detail.get("flavor_notes"),
                    })
                    new_count += 1

                logger.info(f"[艾加咖] 第 {page} 頁 → {new_count} 筆")

                # ── 翻頁 ──────────────────────────────────────────────────
                next_a = soup.select_one("a.next.page-numbers")
                url = next_a["href"] if next_a else None
                page += 1

            except Exception as e:
                logger.warning(f"[艾加咖] 第 {page} 頁失敗：{e}")
                break

        return all_results

    # ─────────────────────────────────────────────────────────────────────────
    def _fetch_detail(self, url: str) -> dict:
        """抓 WooCommerce 商品詳情頁，解析莊園/海拔/品種/風味。"""
        extra = {}
        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "lxml")

            # WooCommerce 短描述 or 完整描述 tab
            desc_div = (
                soup.select_one("div.woocommerce-product-details__short-description") or
                soup.select_one("div#tab-description") or
                soup.select_one(".entry-summary") or
                soup.select_one(".woocommerce-tabs")
            )
            if not desc_div:
                return extra

            text = desc_div.get_text(separator="\n", strip=True)

            for field, pattern in DETAIL_PATTERNS.items():
                m = re.search(pattern, text)
                if m:
                    val = m.group(1).strip().rstrip(".。 ")
                    if val:
                        extra[field] = val

            logger.debug(f"[艾加咖] detail {url} → {extra}")

        except Exception as e:
            logger.debug(f"[艾加咖] detail 頁失敗 {url}：{e}")

        return extra

    # ─────────────────────────────────────────────────────────────────────────
    def _extract(self, text: str, mapping: dict):
        for key, val in mapping.items():
            if key in text:
                return val
        return None


if __name__ == "__main__":
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import logging
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    scraper = CoffeeJakScraper()
    data = scraper.fetch()
    print(f"\n共 {len(data)} 筆：")
    for d in data[:5]:
        print("  ", d)
