"""
scrapers/blackgold.py -- Hei Jin Coffee / Black Gold
https://blackgold.tw/stock/

The inventory page is JavaScript-rendered. Playwright is required.

Install once on your machine:
    pip install playwright
    playwright install chromium

Without Playwright the scraper returns an empty list and logs a warning.
"""
import re
import logging
import time

logger = logging.getLogger(__name__)

BASE_URL  = "https://blackgold.tw"
STOCK_URL = BASE_URL + "/stock/"

PROCESS_MAP = {
    "半水洗": "半水洗",   # 必須在「水洗」之前，避免被截斷匹配
    "濕剝":   "濕剝",
    "水洗":   "水洗",
    "washed":       "水洗",
    "日曬":   "日曬",
    "natural":      "日曬",
    "蜜處理": "蜜處理",
    "honey":        "蜜處理",
    "厭氧":   "厭氧",
    "anaerobic":    "厭氧",
}

ORIGIN_MAP = {
    "衣索比亞": "衣索比亞",
    "ethiopia":    "衣索比亞",
    "肯亞": "肯亞",
    "kenya":       "肯亞",
    "巴西": "巴西",
    "brazil":      "巴西",
    "哥倫比亞": "哥倫比亞",
    "colombia":    "哥倫比亞",
    "瓜地馬拉": "瓜地馬拉",
    "guatemala":   "瓜地馬拉",
    "宏都拉斯": "宏都拉斯",
    "honduras":    "宏都拉斯",
    "哥斯大黎加": "哥斯大黎加",
    "costarica":   "哥斯大黎加",
    "巴拿馬": "巴拿馬",
    "panama":      "巴拿馬",
    "印尼": "印尼",
    "indonesia":   "印尼",
    "葉門": "葉門",
    "yemen":       "葉門",
    "盧安達": "盧安達",
    "rwanda":      "盧安達",
    "坦尚尼亞": "坦尚尼亞",
    "tanzania":    "坦尚尼亞",
}


def _scrape_with_playwright():
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    from bs4 import BeautifulSoup

    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 Chrome/120 Safari/537.36"
        )
        try:
            page.goto(STOCK_URL, wait_until="networkidle", timeout=30_000)
        except PWTimeout:
            logger.warning("[黑金] 頁面載入逾時，嘗試繼續解析")
        except Exception as e:
            logger.warning(f"[黑金] 頁面載入失敗：{e}")
            browser.close()
            return []

        time.sleep(2)
        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "lxml")

    # Strategy 1: try common WordPress product selectors
    SELECTORS = [
        ".product-item", ".bean-item", ".stock-item",
        ".coffee-item", ".offering-item",
        "article.post", ".entry-content article",
        "ul.product-list > li", "ul.bean-list > li",
        ".beans-container .item",
    ]
    items = []
    for sel in SELECTORS:
        items = soup.select(sel)
        if items:
            logger.info(f"[黑金] selector '{sel}' → {len(items)} items")
            break

    # Strategy 2: text-based fallback
    if not items:
        logger.info("[黑金] CSS selectors found nothing; using text fallback")
        results = _text_fallback(soup)
        if not results:
            main = (soup.find("main")
                    or soup.find("div", id=re.compile(r"main|content", re.I))
                    or soup.body)
            preview = main.get_text()[:1500] if main else "(no main element)"
            logger.warning(f"[黑金] 找不到商品，頁面預覽：\n{preview}\n"
                           "請調整 SELECTORS 或改用其他選擇器。")
        return results

    for item in items:
        text = item.get_text(separator=" ", strip=True)
        if not text or len(text) < 5:
            continue

        name = _get_name(item, text)
        if not name:
            continue

        a_tag = item.find("a", href=True)
        href = a_tag["href"] if a_tag else STOCK_URL
        if href.startswith("/"):
            href = BASE_URL + href

        sold = any(k in text for k in ("售完", "缺貨", "sold out"))
        stock = "售完" if sold else "有現貨"

        tl = text.lower()
        results.append({
            "raw_title":     name,
            "price":         None,
            "unit":          "整批",
            "stock_status":  stock,
            "source_url":    href,
            "supplier_name": "黑金咖啡",
            "supplier_type": "小型貿易商",
            "origin":        _extract(tl, ORIGIN_MAP),
            "process":       _extract(tl, PROCESS_MAP),
        })

    logger.info(f"[黑金] 共 {len(results)} 筆")
    return results


def _get_name(item, fallback):
    for sel in ("h1","h2","h3","h4",".name",".title",".product-name"):
        tag = item.select_one(sel)
        if tag:
            n = tag.get_text(strip=True)
            if n:
                return n
    for word in fallback.split():
        if len(word) > 3:
            return word
    return ""


def _text_fallback(soup):
    results = []
    lines = [l.strip() for l in soup.get_text(separator="\n").splitlines() if l.strip()]
    # 所有已知純國名，用來過濾分類標題行
    pure_origins = set(k for k in ORIGIN_MAP if not k.isascii())
    for line in lines:
        origin = _extract(line.lower(), ORIGIN_MAP)
        # 跳過純國名行（分類標題），以及太短的行
        if origin and len(line) >= 6 and line not in pure_origins:
            results.append({
                "raw_title":     line,
                "price":         None,
                "unit":          "整批",
                "stock_status":  "有現貨",
                "source_url":    STOCK_URL,
                "supplier_name": "黑金咖啡",
                "supplier_type": "小型貿易商",
                "origin":        origin,
                "process":       _extract(line.lower(), PROCESS_MAP),
            })
    return results


def _extract(text, mapping):
    for k, v in mapping.items():
        if k in text:
            return v
    return None


try:
    from .base import BaseScraper

    class BlackGoldScraper(BaseScraper):
        source_name = "黑金咖啡"

        def fetch(self, keyword=None):
            try:
                import playwright  # noqa: F401
                return _scrape_with_playwright()
            except ImportError:
                logger.warning(
                    "[黑金] Playwright 未安裝，跳過。\n"
                    "  請執行：pip install playwright && playwright install chromium"
                )
                return []
            except Exception as e:
                logger.warning(f"[黑金] Playwright 爬取失敗：{e}")
                return []

except ImportError:
    class BlackGoldScraper:  # type: ignore[no-redef]
        source_name = "黑金咖啡"
        def run(self, keyword=""):
            return _scrape_with_playwright()


if __name__ == "__main__":
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    data = _scrape_with_playwright()
    print(f"\n\u5171 {len(data)} \u7b46\uff1a")
    for d in data[:10]:
        print("  ", d)
