"""
collector.py — 執行所有爬蟲並寫入資料庫

用法：
  python collector.py          # 執行全部爬蟲
  python collector.py 豐潤     # 只執行名稱含「豐潤」的爬蟲（除錯用）
"""

import sys
import logging
import db
from scrapers import (
    FengjenScraper,
    LinkingCoffeeScraper,
    WanyucoffeeScraper,
    HarucafeScraper,
    BeanSuperScraper,
    BichonScraper,
    BlackGoldScraper,
    CoffeeJakScraper,
    StaticSiteScraper,
    SITE_CONFIGS,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── 全量爬蟲（不依賴關鍵字） ──────────────────────────────────────────────
FULL_SCRAPERS = [
    FengjenScraper(),        # 豐潤股份有限公司   大型貿易商
    LinkingCoffeeScraper(),  # 聯傑咖啡事業       大型貿易商
    WanyucoffeeScraper(),    # 萬友咖啡國際       大型貿易商
    HarucafeScraper(),       # 守成咖啡           大型貿易商
    BeanSuperScraper(),      # 豆超國際股份        大型貿易商
    BichonScraper(),         # 比熊咖啡坊          小型貿易商
    BlackGoldScraper(),      # 黑金咖啡（JS 渲染）
    CoffeeJakScraper(),      # 艾加咖國際貿易       小型貿易商
]


def run_all(filter_name: str = None):
    """
    執行所有（或指定）爬蟲。
    filter_name: 若給定，只跑 source_name 含此字串的爬蟲（方便除錯）。
    """
    db.init_db()

    total = 0
    scrapers = FULL_SCRAPERS + [StaticSiteScraper(cfg) for cfg in SITE_CONFIGS]

    for scraper in scrapers:
        if filter_name and filter_name not in scraper.source_name:
            continue
        try:
            results = scraper.run(keyword="")
            count = _save_results(results)
            db.log_scrape(scraper.source_name, "success", records=count)
            total += count
        except Exception as e:
            logger.error(f"爬蟲 [{scraper.source_name}] 發生未預期錯誤：{e}")
            db.log_scrape(scraper.source_name, "error", error=str(e))

    logger.info(f"✅ 完成，共寫入 {total} 筆上架紀錄")


def _save_results(results: list[dict]) -> int:
    count = 0
    for r in results:
        try:
            supplier_id = db.upsert_supplier(
                r["supplier_name"],
                type_=r.get("supplier_type", "未知"),
            )
            bean_id = db.insert_bean(
                name=r["raw_title"],
                english_name=r.get("english_name"),
                origin=r.get("origin"),
                region=r.get("region"),
                farm=r.get("farm"),
                variety=r.get("variety"),
                process=r.get("process"),
                grade=r.get("grade"),
                screen_size=r.get("screen_size"),
                altitude=r.get("altitude"),
                flavor_notes=r.get("flavor_notes"),
                packaging=r.get("packaging"),
                description=r.get("description"),
                crop_year=r.get("crop_year"),
            )
            db.insert_listing(
                bean_id=bean_id,
                supplier_id=supplier_id,
                price=r.get("price"),
                unit=r.get("unit", "kg"),
                stock_status=r.get("stock_status", "未知"),
                source_url=r.get("source_url"),
                raw_title=r["raw_title"],
            )
            count += 1
        except Exception as e:
            logger.warning(f"寫入失敗：{e} | {r.get('raw_title', '')}")
    return count


if __name__ == "__main__":
  