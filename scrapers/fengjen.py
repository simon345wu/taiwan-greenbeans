"""
scrapers/fengjen.py — 豐潤股份有限公司
https://www.fengjen.com.tw/catalog/coffeeBean/

結構：靜態 HTML，分頁列表 + detail 頁
商品：產品名稱、英文名、品種、規格、等級、產區、海拔、處理法、風味、包裝（無公開價格，詢價制）
"""

import re
import logging
from bs4 import BeautifulSoup
from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://www.fengjen.com.tw"
CATALOG_URL = BASE_URL + "/catalog/coffeeBean/?page={page}"

PROCESS_MAP = {
    "水洗": "水洗", "Washed": "水洗",
    "日曬": "日曬", "Natural": "日曬",
    "蜜處理": "蜜處理", "Honey": "蜜處理",
    "半水洗": "半水洗", "濕剝": "濕剝", "厭氧": "厭氧",
}

ORIGIN_MAP = {
    "巴西": "巴西", "玻利維亞": "玻利維亞", "哥倫比亞": "哥倫比亞",
    "哥斯大黎加": "哥斯大黎加", "薩爾瓦多": "薩爾瓦多", "衣索匹亞": "衣索匹亞",
    "瓜地馬拉": "瓜地馬拉", "宏都拉斯": "宏都拉斯", "印尼": "印尼",
    "牙買加": "牙買加", "肯亞": "肯亞", "尼加拉瓜": "尼加拉瓜",
    "新幾內亞": "新幾內亞", "巴拿馬": "巴拿馬", "盧安達": "盧安達",
    "聖海倫娜": "聖海倫娜", "坦尚尼亞": "坦尚尼亞", "葉門": "葉門",
    "印度": "印度", "厄瓜多爾": "厄瓜多爾", "墨西哥": "墨西哥",
    "尚比亞": "尚比亞", "馬拉威": "馬拉威",
}

# Detail 頁面欄位對應（支援中文全形空格）
DETAIL_FIELDS = {
    "english_name":  None,                  # 從 <em> 標籤取得
    "farm":          r"莊\s*園[：:]\s*(.+)",
    "variety":       r"品\s*種[：:]\s*(.+)",
    "screen_size":   r"規\s*格[：:]\s*(.+)",
    "grade":         r"等\s*級[：:]\s*(.+)",
    "region":        r"產\s*區[：:]\s*(.+)",
    "altitude":      r"海\s*拔[：:]\s*(.+)",
    "process":       r"精製方式[：:]\s*(.+)",
    "flavor_notes":  r"參考風味[：:]\s*(.+)",
    "packaging":     r"包裝方式\s*[：:]\s*(.+)",
}


class FengjenScraper(BaseScraper):
    source_name = "豐潤"

    def fetch(self, keyword: str = None) -> list[dict]:
        """全量爬取列表頁，再逐一進入 detail 頁取完整資料"""
        results = []
        page = 1

        while True:
            url = CATALOG_URL.format(page=page)
            try:
                resp = self.get(url)
                soup = BeautifulSoup(resp.text, "lxml")
                items = soup.select("h3 > a[href*='/catalog-detail/']")
                if not items:
                    break

                for a in items:
                    name = a.get_text(strip=True)
                    href = BASE_URL + a["href"] if a["href"].startswith("/") else a["href"]

                    # 先用列表頁的基本資訊
                    h3 = a.parent
                    pkg_list = ""
                    for sib in h3.next_siblings:
                        text = sib.get_text(strip=True) if hasattr(sib, "get_text") else str(sib).strip()
                        if text and "加入詢價" not in text and "View More" not in text:
                            pkg_list = text
                            break

                    # 抓 detail 頁取完整資料
                    detail = self._fetch_detail(href)

                    results.append({
                        "raw_title":    name,
                        "english_name": detail.get("english_name"),
                        "price":        None,
                        "unit":         self._parse_unit(detail.get("packaging") or pkg_list),
                        "stock_status": "詢價",
                        "source_url":   href,
                        "supplier_name":"豐潤股份有限公司",
                        "supplier_type":"大型貿易商",
                        "origin":       self._extract(name, ORIGIN_MAP),
                        "region":       detail.get("region"),
                        "farm":         detail.get("farm"),
                        "variety":      detail.get("variety"),
                        "process":      detail.get("process") or self._extract(name, PROCESS_MAP),
                        "grade":        detail.get("grade"),
                        "screen_size":  detail.get("screen_size"),
                        "altitude":     detail.get("altitude"),
                        "flavor_notes": detail.get("flavor_notes"),
                        "packaging":    detail.get("packaging") or pkg_list,
                        "description":  detail.get("description"),
                    })

                logger.info(f"[豐潤] 第 {page} 頁 → {len(items)} 筆")

                next_btn = soup.select_one("a[href*='?page={}']".format(page + 1))
                if not next_btn:
                    break
                page += 1

            except Exception as e:
                logger.warning(f"[豐潤] 第 {page} 頁失敗：{e}")
                break

        return results

    def _fetch_detail(self, url: str) -> dict:
        """進入 detail 頁解析所有欄位"""
        info = {}
        try:
            resp = self.get(url)
            soup = BeautifulSoup(resp.text, "lxml")

            # 英文名稱：在 h1 後面的 <em> 或 <i>
            en = soup.select_one("h1 ~ em, h1 ~ p em, h1 + p")
            if en:
                info["english_name"] = en.get_text(strip=True)

            # 主要內容區：抓含欄位標籤的段落文字
            # 豐潤 detail 頁的欄位都在 <p> 裡，用 <br> 分隔
            content_area = soup.select_one("h1")
            if not content_area:
                return info

            # 取 h1 之後所有文字節點（含 <br> 段落）
            full_text = ""
            for el in content_area.find_all_next(string=True):
                # 遇到「產品說明」區塊之後的長文描述，停止欄位解析
                parent_tag = el.parent.name if el.parent else ""
                if parent_tag in ("script", "style"):
                    continue
                full_text += el + "\n"

            # 用 regex 解析各欄位
            for field, pattern in DETAIL_FIELDS.items():
                if pattern is None:
                    continue
                m = re.search(pattern, full_text)
                if m:
                    info[field] = m.group(1).strip()

            # 產品說明：抓 <h2> 後面的段落
            desc_h2 = soup.find("h2")
            if desc_h2:
                desc_parts = []
                for sib in desc_h2.next_siblings:
                    t = sib.get_text(strip=True) if hasattr(sib, "get_text") else ""
                    if t and len(t) > 10:
                        desc_parts.append(t)
                    if len(desc_parts) >= 3:
                        break
                if desc_parts:
                    info["description"] = " ".join(desc_parts)

        except Exception as e:
            logger.debug(f"[豐潤] detail 解析失敗 {url}：{e}")
        return info

    def _extract(self, text: str, mapping: dict):
        for key, val in mapping.items():
            if key in text:
                return val
        return None

    def _parse_unit(self, pkg_text: str) -> str:
        if not pkg_text:
            return "整批"
        if "1公斤" in pkg_text:
            return "1kg"
        if "4公斤" in pkg_text:
            return "4kg"
        if "5公斤" in pkg_text:
            return "5kg"
      