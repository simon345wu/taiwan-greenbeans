"""
scrapers/bichon.py — 比熊咖啡坊
https://www.bichoncoffee.com

GogoShop 平台，按產區爬生豆分類，商品有公開價格（可能為範圍價）。
小量烘焙兼生豆供應商，豆款含亞洲、非洲、中南美洲。
"""

import re
import logging
from urllib.parse import urljoin, quote
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://www.bichoncoffee.com"

# 生豆分類頁（路徑含中文需 URL encode）
BEAN_CATEGORIES = [
    ("亞洲",       "/categories/asia"),
    ("非洲",       "/categories/africa"),
    ("中南美洲",   "/categories/CSA"),
    ("大洋洲/其他", "/categories/" + quote("產區：大洋洲", safe="")),
    ("新品",       "/categories/" + quote("生豆新品",     safe="")),
]

PROCESS_MAP = {
    "水洗": "水洗", "Washed": "水洗",
    "日曬": "日曬", "Natural": "日曬",
    "蜜處理": "蜜處理", "Honey": "蜜處理",
    "紅蜜": "蜜處理",
    "厭氧": "厭氧", "Anaerobic": "厭氧",
}

# GogoShop detail 頁常見結構化欄位
DETAIL_PATTERNS = {
    "farm":         r"莊\s*園[：:]\s*([^\n\r。；,，]+)",
    "altitude":     r"海\s*拔[：:]\s*([^\n\r。；,，]+)",
    "variety":      r"品\s*種[：:]\s*([^\n\r。；,，]+)",
    "flavor_notes": r"風\s*味[：:]\s*([^\n\r。；]+)",
    "process":      r"處\s*理\s*法[：:]\s*([^\n\r。；,，]+)",
    "region":       r"產\s*區[：:]\s*([^\n\r。；,，]+)",
    "grade":        r"等\s*級[：:]\s*([^\n\r。；,，]+)",
    "crop_year":    r"產\s*季[：:]\s*([^\n\r。；,，]+)",
}

ORIGIN_MAP = {
    "衣索比亞": "衣索比亞", "Ethiopia": "衣索比亞",
    "肯亞":     "肯亞",     "Kenya":    "肯亞",
    "印尼":     "印尼",     "Indonesia": "印尼",
    "峇里島":   "印尼",     "Bali":     "印尼",
    "爪哇":     "印尼",     "Java":     "印尼",
    "曼特寧":   "印尼",
    "巴西":     "巴西",     "Brazil":   "巴西",
    "哥倫比亞": "哥倫比亞", "Colombia": "哥倫比亞",
    "瓜地馬拉": "瓜地馬拉", "Guatemala": "瓜地馬拉",
    "哥斯大黎加": "哥斯大黎加", "Costa Rica": "哥斯大黎加",
    "尼加拉瓜": "尼加拉瓜", "Nicaragua": "尼加拉瓜",
    "宏都拉斯": "宏都拉斯", "Honduras": "宏都拉斯",
    "巴拿馬":   "巴拿馬",   "Panama":   "巴拿馬",
    "夏威夷":   "夏威夷",   "Hawaii":   "夏威夷",
    "葉門":     "葉門",
    "盧安達":   "盧安達",   "Rwanda":   "盧安達",
}


class BichonScraper(BaseScraper):
    source_name = "比熊咖啡坊"

    def fetch(self, keyword: str = None) -> list[dict]:
        all_results = []
        seen_urls: set[str] = set()

        for cat_name, cat_path in BEAN_CATEGORIES:
            cat_url = BASE_URL + cat_path
            try:
                resp = self.get(cat_url)
                soup = BeautifulSoup(resp.text, "lxml")

                count = 0
                # GogoShop：商品名稱在 <h3> 內的 <a>
                for h3 in soup.find_all("h3"):
                    a = h3.find("a", href=lambda h: h and "/products/" in h)
                    if not a:
                        continue

                    href = urljoin(BASE_URL, a["href"])
                    href_clean = href.split("?")[0]   # 去除 ?path= 等查詢參數
                    if href_clean in seen_urls:
                        continue
                    seen_urls.add(href_clean)

                    name = h3.get_text(strip=True)
                    if not name:
                        continue

                    # ── 找產品容器，向上最多 6 層 ─────────────────────────
                    container = h3
                    for _ in range(6):
                        if container.parent:
                            container = container.parent
                        if "NT$" in container.get_text():
                            break

                    # ── 價格：優先取 <ins>（促銷現價），否則取第一個 NT$ ──
                    price = None
                    ins_tag = container.find("ins")
                    price_source = ins_tag.get_text() if ins_tag else container.get_text()
                    price_matches = re.findall(r"NT\$\s*([\d,]+)", price_source)
                    if price_matches:
                        price = float(price_matches[0].replace(",", ""))

                    # ── 庫存 ───────────────────────────────────────────────
                    container_text = container.get_text()
                    stock = "售完" if any(k in container_text for k in ("售完", "缺貨")) else "現貨"

                    # 抓 detail 頁取得莊園/海拔/品種/風味
                    detail = self._fetch_detail(href_clean, name)

                    all_results.append({
                        "raw_title":     name,
                        "price":         price,
                        "unit":          "g/kg",
                        "stock_status":  stock,
                        "source_url":    href_clean,
                        "supplier_name": "比熊咖啡坊",
                        "supplier_type": "小型貿易商",
                        "origin":        self._extract(name, ORIGIN_MAP),
                        "process":       detail.get("process") or self._extract(name, PROCESS_MAP),
                        "region":        detail.get("region"),
                        "farm":          detail.get("farm"),
                        "altitude":      detail.get("altitude"),
                        "variety":       detail.get("variety"),
                        "grade":         detail.get("grade"),
                        "flavor_notes":  detail.get("flavor_notes"),
                        "crop_year":     detail.get("crop_year"),
                    })
                    count += 1

                logger.info(f"[比熊] {cat_name} → {count} 筆")

            except Exception as e:
                logger.warning(f"[比熊] {cat_name} 爬取失敗：{e}")

        return all_results

    def _fetch_detail(self, url: str, name: str) -> dict:
        """
        進入 GogoShop 商品 detail 頁，解析莊園/海拔/品種/風味等。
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

            # GogoShop 常見的商品描述 selector
            desc_div = (
                soup.select_one("div.product-description") or
                soup.select_one("div.product-detail") or
                soup.select_one("div#description") or
                soup.select_one("div.description") or
                soup.select_one("article")
            )
            text = desc_div.get_text(separator="\n") if desc_div else soup.get_text(separator="\n")

            for field, pattern in DETAIL_PATTERNS.items():
                m = re.search(pattern, text)
                if m:
                    val = m.group(1).strip()
                    if val:
                        extra[field] = val

            logger.debug(f"[比熊] detail {url} → {extra}")

        except Exception as e:
            logger.debug(f"[比熊] detail 頁失敗 {url}：{e}")

        return extra

    def _extract(self, text: str, mapping: dict):
        for key, val in mapping.items():
            if key in text:
                return val
        return None
