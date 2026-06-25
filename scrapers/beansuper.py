"""
scrapers/beansuper.py — 豆超國際股份有限公司
https://www.beansuper.com

WACA 電商平台。從各產地分類頁取得 detail URL，再進 detail 頁解析豐富欄位。
無公開報價（詢價制：我要詢問）。
"""

import re
import logging
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://www.beansuper.com"

# 咖啡生豆各產地分類（略過器具/活動）
BEAN_CATEGORIES = [
    ("巴西",     "130321"),
    ("哥倫比亞", "130318"),
    ("瓜地馬拉", "132910"),
    ("衣索比亞", "130319"),
    ("肯亞",     "139865"),
    ("泰國",     "177764"),
    ("巴拿馬",   "130320"),
    ("印尼",     "136975"),
    ("牙買加",   "136972"),
    ("台灣",     "130323"),
    ("越南",     "136976"),
    ("競標豆",   "130317"),
]

# detail 頁結構化欄位（regex）
DETAIL_PATTERNS = {
    "origin":       r"國\s*家[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "process":      r"處\s*理\s*法[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "grade":        r"等\s*級[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "farm":         r"莊\s*園[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "variety":      r"品\s*種[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "screen_size":  r"目\s*數[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "altitude":     r"海\s*拔[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "region":       r"產\s*區[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "crop_year":    r"產\s*季[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "packaging":    r"包\s*裝\s*規\s*格[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
    "flavor_notes": r"風\s*味[：:]\s*([^\n\r☕★●▌✨🌱🔥📦►\->]+)",
}


class BeanSuperScraper(BaseScraper):
    source_name = "豆超國際"

    def fetch(self, keyword: str = None) -> list[dict]:
        all_results = []
        seen_urls: set[str] = set()

        for origin_name, cat_id in BEAN_CATEGORIES:
            cat_url = f"{BASE_URL}/category/{cat_id}"
            product_urls = self._get_product_urls(cat_url, origin_name)

            for url in product_urls:
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                detail = self._fetch_detail(url)
                if not detail or not detail.get("name"):
                    continue

                all_results.append({
                    "raw_title":     detail["name"],
                    "english_name":  None,
                    "price":         None,
                    "unit":          "整批",
                    "stock_status":  detail.get("stock_status", "詢價"),
                    "source_url":    url,
                    "supplier_name": "豆超國際股份有限公司",
                    "supplier_type": "大型貿易商",
                    "origin":        self._clean(detail.get("origin")),
                    "region":        self._clean(detail.get("region")),
                    "farm":          self._clean(detail.get("farm")),
                    "variety":       self._clean(detail.get("variety")),
                    "process":       self._clean(detail.get("process")),
                    "grade":         self._clean(detail.get("grade")),
                    "screen_size":   self._clean(detail.get("screen_size")),
                    "altitude":      self._clean(detail.get("altitude")),
                    "flavor_notes":  self._clean(detail.get("flavor_notes")),
                    "packaging":     self._clean(detail.get("packaging")),
                    "crop_year":     self._clean(detail.get("crop_year")),
                })

        logger.info(f"[豆超] 總計 {len(all_results)} 筆")
        return all_results

    def _get_product_urls(self, cat_url: str, origin_name: str) -> list[str]:
        """從分類頁取得所有 product/detail 連結"""
        urls = []
        try:
            resp = self.get(cat_url)
            soup = BeautifulSoup(resp.text, "lxml")
            for a in soup.select("a[href*='/product/detail/']"):
                href = a["href"]
                full = href if href.startswith("http") else BASE_URL + href
                if full not in urls:
                    urls.append(full)
            logger.info(f"[豆超] {origin_name} → {len(urls)} 筆")
        except Exception as e:
            logger.warning(f"[豆超] 分類頁失敗 {cat_url}：{e}")
        return urls

    def _fetch_detail(self, url: str) -> dict:
        """進入 detail 頁，解析完整生豆資料"""
        info: dict = {}
        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "lxml")

            # 商品名稱
            h1 = soup.find("h1")
            info["name"] = h1.get_text(strip=True) if h1 else ""

            # 全頁文字（用於 regex 解析）
            full_text = soup.get_text(separator="\n")

            # 庫存狀態
            if "已售完" in full_text:
                info["stock_status"] = "售完"
            else:
                info["stock_status"] = "詢價"

            # 解析結構化欄位
            for field, pattern in DETAIL_PATTERNS.items():
                m = re.search(pattern, full_text)
                if m:
                    info[field] = m.group(1).strip()

        except Exception as e:
            logger.debug(f"[豆超] 詳情頁失敗 {url}：{e}")

        return info

    def _clean(self, val: str | None) -> str | None:
        """清除多餘空白與特殊字元"""
        if not val:
            return None
        cleaned = val.strip().strip("：:")
        return cleaned if cleaned else None
