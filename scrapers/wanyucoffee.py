"""
scrapers/wanyucoffee.py — 萬友咖啡國際有限公司
https://www.wanyucoffee.com/products

Shopline 平台，商品列表含公開價格與庫存狀態
每頁 48 筆，自動分頁爬完所有商品
"""

import re
import logging
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://www.wanyucoffee.com"
LIST_URL = BASE_URL + "/products?page={page}&sort_by=&order_by=&limit=48"

PROCESS_MAP = {
    "水洗": "水洗", "Washed": "水洗",
    "日曬": "日曬", "Natural": "日曬",
    "蜜處理": "蜜處理", "Honey": "蜜處理",
    "厭氧": "厭氧", "Anaerobic": "厭氧",
}

ORIGIN_MAP = {
    "衣索比亞": "衣索比亞", "Ethiopia": "衣索比亞",
    "肯亞":     "肯亞",     "Kenya":     "肯亞",
    "巴西":     "巴西",     "Brazil":    "巴西",
    "哥倫比亞": "哥倫比亞", "Colombia":  "哥倫比亞",
    "玻利維亞": "玻利維亞", "Bolivia":   "玻利維亞",
    "厄瓜多":   "厄瓜多",   "Ecuador":   "厄瓜多",
    "祕魯":     "祕魯",     "Peru":      "祕魯",
    "瓜地馬拉": "瓜地馬拉", "Guatemala": "瓜地馬拉",
    "尼加拉瓜": "尼加拉瓜", "Nicaragua": "尼加拉瓜",
    "宏都拉斯": "宏都拉斯", "Honduras":  "宏都拉斯",
    "巴拿馬":   "巴拿馬",   "Panama":    "巴拿馬",
    "哥斯大黎加": "哥斯大黎加", "Costa Rica": "哥斯大黎加",
    "牙買加":   "牙買加",   "Jamaica":   "牙買加",
    "夏威夷":   "夏威夷",   "Hawaii":    "夏威夷",
    "坦尚尼亞": "坦尚尼亞", "Tanzania":  "坦尚尼亞",
    "剛果":     "剛果",     "Congo":     "剛果",
    "印度":     "印度",     "India":     "印度",
    "印尼":     "印尼",     "Indonesia": "印尼",
    "台灣":     "台灣",     "Taiwan":    "台灣",
    "英國":     "英國",     "UK":        "英國",
}


class WanyucoffeeScraper(BaseScraper):
    source_name = "萬友咖啡"

    def fetch(self, keyword: str = None) -> list[dict]:
        all_results = []
        seen_urls: set[str] = set()
        page = 1

        while True:
            url = LIST_URL.format(page=page)
            try:
                resp = self.get(url)
                soup = BeautifulSoup(resp.text, "lxml")

                # Shopline 的商品卡片是一個包含 NT$ 的完整 <a> 標籤
                # href 格式：/products/slug （不含查詢字串）
                new_count = 0
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    # Shopline 有時輸出完整 URL，有時輸出相對路徑，統一轉成絕對路徑後再比對
                    full_url = urljoin(BASE_URL, href)
                    # 必須是 /products/slug 格式（非 /products 本身、非查詢頁）
                    path = full_url[len(BASE_URL):]   # 去掉 https://www.wanyucoffee.com
                    if not re.match(r"^/products/[A-Za-z0-9\-]", path):
                        continue
                    if full_url in seen_urls:
                        continue
                    # full_url already set above via urljoin
                    text = a.get_text(separator=" ", strip=True)
                    if not text or "NT$" not in text:
                        continue   # 跳過不含價格的導覽連結

                    seen_urls.add(full_url)

                    # ── 商品名稱 ─────────────────────────────────────────
                    # 實際格式：「加入購物車 加入購物車 {名稱} NT$XXX 加入購物車」
                    # 售完格式：「售完 【完售】- {名稱} NT$XXX 加入購物車」
                    # 名稱固定在 NT$ 之前 → 先切出 NT$ 左側
                    before_price = re.split(r"NT\$", text, 1)[0]
                    # 去除開頭的「加入購物車」與「售完」重複字樣
                    name_raw = re.sub(r"^(加入購物車\s*)+", "", before_price).strip()
                    name_raw = re.sub(r"^售完\s*", "", name_raw).strip()
                    # 去除售完標籤 【完售】-、【售完】- 等
                    name = re.sub(r"^【[^】]+】-?\s*", "", name_raw).strip()
                    if not name:
                        continue

                    # ── 庫存 ────────────────────────────────────────────
                    sold_out = any(kw in text for kw in ("售完", "完售", "缺貨"))
                    stock = "售完" if sold_out else "現貨"

                    # ── 價格 ────────────────────────────────────────────
                    price_match = re.search(r"NT\$\s*([\d,]+)", text)
                    price = float(price_match.group(1).replace(",", "")) if price_match else None

                    # ── detail 頁：從 meta description 取海拔/品種/等級 ──
                    detail = self._fetch_detail(full_url, name)

                    all_results.append({
                        "raw_title":     name,
                        "price":         price,
                        "unit":          "kg",
                        "stock_status":  stock,
                        "source_url":    full_url,
                        "supplier_name": "萬友咖啡國際有限公司",
                        "supplier_type": "大型貿易商",
                        "origin":        self._extract(name, ORIGIN_MAP),
                        "region":        detail.get("region"),
              