"""
scheduler.py — 定期自動執行爬蟲

用法：
  python scheduler.py          # 啟動排程（背景持續執行）
  python scheduler.py --once   # 立即執行一次後離開
"""

import sys
import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from collector import run_all
from config import DEFAULT_KEYWORDS, SCHEDULE_CRON

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def job():
    logger.info("=== 排程觸發：開始爬取 ===")
    run_all(DEFAULT_KEYWORDS)
    logger.info("=== 本次爬取完成 ===")


if __name__ == "__main__":
    if "--once" in sys.argv:
        job()
        sys.exit(0)

    scheduler = BlockingScheduler(timezone="Asia/Taipei")
    scheduler.add_job(
        job,
        trigger=CronTrigger.from_crontab(SCHEDULE_CRON, timezone="Asia/Taipei"),
        id="main_scrape",
        name="台灣生豆爬蟲",
        misfire_grace_time=300,
    )
    logger.info(f"排程已啟動，Cron: {SCHEDULE_CRON}（台北時間）")
    logger.info("按 Ctrl+C 停止")
    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("排程已停止")
