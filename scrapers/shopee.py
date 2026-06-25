"""
scrapers/shopee.py — 蝦皮台灣生豆搜尋

蝦皮有公開的搜尋 API（非官方），可直接打 JSON。
注意：蝦皮可能隨時改版，如失效請更新 endpoint。
"""

import re
import logging
from urllib.parse import quote
from .base import BaseScraper

logger = logging.getLogger(__name__)

# 蝦皮台灣非官方搜尋 API
SHOPEE_SEARCH_URL = "https://shopee.tw/api/v4/search/search_items"


class ShopeeScraper(BaseScraper):
    source_name = "shopee"

    def fetch(self, keyword: str) -> list[dict]:
        results = []
        params = {
            "keyword": keyword,
            "limit": 50,
            "newest": 0,
            "order": "desc",
            "page_type": "search",
            "scenario": "PAGE_GLOBAL_SEARCH",
            "version": 2,
        }
        # 蝦皮需要額外 referer header（中文必須 URL encode，否則 latin-1 編碼失敗）
        headers = {
            "Referer": f"https://shopee.tw/search?keyword={quote(keyword)}",
            "X-Api-Source": "pc",
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
        }
        try:
            resp = self.get(SHOPEE_SEARCH_URL, params=params, headers=headers)
            data = resp.json()
            items = data.get("items", []) or []
            for item in items:
                info = item.get("item_basic", {})
                name = info.get("name", "")
                # 只保留包含關鍵字的商品
                if keyword not in name and "生豆" not in name and "green bean" not in name.lower():
                    continue
                price_min = info.get("price_min", 0) / 100000  # 蝦皮價格單位為分
                stock = "現貨" if info.get("stock", 0) > 0 else "缺貨"
                shop_name = info.get("shop_name", "未知賣家")
                item_id = info.get("itemid")
                shop_id = info.get("shopid")
                url = f"https://shopee.tw/product/{shop_id}/{item_id}" if item_id else ""

                results.append({
                    "raw_title": name,
                    "price": round(price_min, 1),
                    "unit": self._guess_unit(name),
                    "stock_status": stock,
                    "source_url": url,
                    "supplier_name": shop_name,
                    "supplier_type": "小型貿易商",  # 蝦皮賣家預設為小型
                    "origin": self._extract_origin(name),
                    "process": self._extract_process(name),
                })
        except Exception as e:
            logger.warning(f"[shopee] 搜尋失敗：{e}")
        return results

    # ── 簡易解析輔助 ────────────────────────────────────
    ORIGINS = ["衣索比亞", "埃塞俄比亞", "哥倫比亞", "巴西", "肯亞", "耶加", "瓜地馬拉",
               "印尼", "巴拿馬", "哥斯大黎加", "宏都拉斯", "盧安達", "蒲隆地",
               "Ethiopia", "Colombia", "Brazil", "Kenya", "Guatemala"]
    PROCESSES = ["水洗", "日曬", "蜜處理", "厭氧", "雙重", "發酵",
                 "Washed", "Natural", "Honey"]

    def _extract_origin(self, text: str) -> str | None:
        for o in self.ORIGINS:
            if o in text:
                return o
        return None

    def _extract_process(self, text: str) -> str | None:
        for p in self.PROCESSES:
            if p in text:
                return p
        return None

    def _guess_unit(self, text: str) -> str:
        if "100g" in text or "100 g" in text:
            return "100g"
        if "磅" in text or "lb" in text.lower():
            return "lb"
        return "kg"
