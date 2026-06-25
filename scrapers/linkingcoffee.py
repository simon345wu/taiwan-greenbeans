"""
scrapers/linkingcoffee.py — 聯傑咖啡事業股份有限公司
https://www.linkingcoffee.com.tw/web/product/product.jsp

結構：JSP 靜態 HTML
商品：產品名稱、網路價、庫存狀態
分類：非洲 / 中美洲 / 南美洲 / 亞洲 / 海島 / 特價 / 商業豆 等
"""

import re
import logging
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://www.linkingcoffee.com.tw"
PRODUCT_LIST_URL = BASE_URL + "/web/product/product_list.jsp"

# 所有主分類 dm_id（從官網確認）
MAIN_CATEGORIES = [
    ("非洲",    "DM1601897909383"),
    ("中美洲",  "DM1601897917904"),
    ("南美洲",  "DM1601897927037"),
    ("亞洲",    "DM1601897899323"),
    ("海島",    "DM1660580129347"),
    ("特價商品","DM1601897943446"),
    ("商業用豆","DM1665129027111"),
    ("藝妓",    "DM1733395718377"),
    ("競標批次","DM1733395713844"),
]

PROCESS_MAP = {
    "水洗": "水洗", "Washed": "水洗",
    "日曬": "日曬", "Natural": "日曬",
    "蜜處理": "蜜處理", "Honey": "蜜處理",
    "厭氧": "厭氧",
}

# detail 頁常見結構化欄位
DETAIL_PATTERNS = {
    "farm":         r"莊\s*園[：:]\s*([^\n\r。；,，]+)",
    "altitude":     r"海\s*拔[：:]\s*([^\n\r。；,，]+)",
    "variety":      r"品\s*種[：:]\s*([^\n\r。；,，]+)",
    "flavor_notes": r"風\s*味[：:]\s*([^\n\r。；]+)",
    "process":      r"處\s*理\s*法[：:]\s*([^\n\r。；,，]+)",
    "region":       r"產\s*區[：:]\s*([^\n\r。；,，]+)",
    "grade":        r"等\s*級[：:]\s*([^\n\r。；,，]+)",
}

ORIGIN_MAP = {
    "衣索比亞": "衣索比亞", "Ethiopia": "衣索比亞",
    "肯亞": "肯亞", "Kenya": "肯亞",
    "盧安達": "盧安達", "Rwanda": "盧安達",
    "坦尚尼亞": "坦尚尼亞", "Tanzania": "坦尚尼亞",
    "哥倫比亞": "哥倫比亞", "Colombia": "哥倫比亞",
    "巴西": "巴西", "Brazil": "巴西",
    "巴拿馬": "巴拿馬", "Panama": "巴拿馬",
    "瓜地馬拉": "瓜地馬拉", "Guatemala": "瓜地馬拉",
    "哥斯大黎加": "哥斯大黎加", "Costa Rica": "哥斯大黎加",
    "宏都拉斯": "宏都拉斯", "Honduras": "宏都拉斯",
    "印尼": "印尼", "Indonesia": "印尼",
    "牙買加": "牙買加", "Jamaica": "牙買加",
}


class LinkingCoffeeScraper(BaseScraper):
    source_name = "聯傑"

    def fetch(self, keyword: str = None) -> list[dict]:
        """全量爬取所有分類下的商品，keyword 不使用"""
        all_results = []
        seen_urls = set()  # 避免同一商品被多個分類重複抓取

        for cat_name, dm_id in MAIN_CATEGORIES:
            sub_urls = self._get_subcategory_urls(dm_id)
            logger.info(f"[聯傑] {cat_name} → {len(sub_urls)} 個子分類")

            for sub_url in sub_urls:
                products = self._scrape_list_page(sub_url)
                for p in products:
                    if p["source_url"] not in seen_urls:
                        seen_urls.add(p["source_url"])
                        all_results.append(p)

        return all_results

    def _get_subcategory_urls(self, dm_id: str) -> list[str]:
        """取得某主分類下所有子分類的 URL（含主分類本身）"""
        main_url = f"{PRODUCT_LIST_URL}?dm_id={dm_id}"
        urls = [main_url]
        try:
            resp = self.get(main_url)
            soup = BeautifulSoup(resp.text, "lxml")
            # 左側 nav 的子分類連結
            for a in soup.select(f"a[href*='dm_id={dm_id}'][href*='last_id=']"):
                full = urljoin(main_url, a["href"])
                if full not in urls:
                    urls.append(full)
        except Exception as e:
            logger.warning(f"[聯傑] 取得子分類失敗 dm_id={dm_id}：{e}")
        return urls

    def _scrape_list_page(self, url: str) -> list[dict]:
        results = []
        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "lxml")

            # 只取有文字的商品連結（略過圖片連結）
            product_links = [
                a for a in soup.select("a[href*='product_in.jsp'][href*='pd_id=']")
                if a.get_text(strip=True)
            ]

            # 排重（同一商品頁可能在多個子分類出現）
            seen = {}
            for a in product_links:
                href = urljoin(url, a["href"])
                if href not in seen:
                    seen[href] = a

            for href, a in seen.items():
                name = a.get_text(strip=True)
                if not name:
                    continue

                # 價格：在商品名 <a> 之後的文字節點裡找「網路價：XXX 元」
                price = None
                stock = "現貨"
                # 往後找最多 5 個兄弟節點
                for sib in list(a.next_siblings)[:5]:
                    sib_text = sib.get_text(strip=True) if hasattr(sib, "get_text") else str(sib).strip()
                    if not price:
                        m = re.search(r"網路價[：:]\s*([\d,]+)\s*元", sib_text)
                        if m:
                            price = float(m.group(1).replace(",", ""))
                    if "售完" in sib_text or "補貨中" in sib_text:
                        stock = "缺貨/補貨中"
                    elif "預購" in sib_text:
                        stock = "預購"

                # 抓 detail 頁取得莊園/海拔/品種/風味
                detail = self._fetch_detail(href, name)

                results.append({
                    "raw_title":     name,
                    "price":         price,
                    "unit":          "kg",
                    "stock_status":  stock,
                    "source_url":    href,
                    "supplier_name": "聯傑咖啡事業股份有限公司",
                    "supplier_type": "大型貿易商",
                    "origin":        self._extract(name, ORIGIN_MAP),
                    "process":       detail.get("process") or self._extract(name, PROCESS_MAP),
                    "region":        detail.get("region"),
                    "farm":          detail.get("farm"),
                    "altitude":      detail.get("altitude"),
                    "variety":       detail.get("variety"),
                    "grade":         detail.get("grade"),
                    "flavor_notes":  detail.get("flavor_notes"),
                })

            logger.info(f"[聯傑] {url.split('?')[1][:40]} → {len(results)} 筆")
        except Exception as e:
            logger.warning(f"[聯傑] 爬取失敗 {url}：{e}")
        return results

    def _fetch_detail(self, url: str, name: str) -> dict:
        """
        進入商品 detail 頁解析莊園、海拔、品種等欄位。
        聯傑 JSP 頁面是靜態 HTML，商品說明通常在 <div class="product-info"> 或類似容器。
        失敗時 graceful fallback：只從品名抓莊園，其他欄位保持空。
        """
        extra: dict = {}
        # 先從品名抓莊園（不論 detail 頁是否成功）
        farm_m = re.search(r"[^\s　，。、]+(?:莊園|處理廠|處理場|合作社)", name)
        if farm_m:
            extra["farm"] = farm_m.group(0)

        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "lxml")

            # 嘗試找商品描述區塊（聯傑 JSP 常見 selector）
            desc_div = (
                soup.select_one("div.product-info") or
                soup.select_one("div.product-detail") or
                soup.select_one("div#productDetail") or
                soup.select_one("td.product-description") or
                soup.select_one("div.content")
            )
            text = desc_div.get_text(separator="\n") if desc_div else soup.get_text(separator="\n")

            for field, pattern in DETAIL_PATTERNS.items():
                m = re.search(pattern, text)
                if m:
                    val = m.group(1).strip()
                    if val:
                        extra[field] = val

            logger.debug(f"[聯傑] detail {url} → {extra}")

        except Exception as e:
            logger.debug(f"[聯傑] detail 頁失敗 {url}：{e}")

        return extra

    def _extract(self, text: str, mapping: dict) -> str | None:
        for key, val in mapping.items():
            if key in text:
                return val
        return None
