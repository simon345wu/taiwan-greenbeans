"""
scrapers/base.py — 爬蟲基底類別
"""

import time
import random
import logging
import requests
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}


class BaseScraper(ABC):
    source_name: str = "unknown"

    def __init__(self, delay_range=(2, 5)):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.delay_range = delay_range

    def polite_sleep(self):
        """禮貌性延遲，避免對目標網站造成負擔"""
        t = random.uniform(*self.delay_range)
        logger.debug(f"[{self.source_name}] sleep {t:.1f}s")
        time.sleep(t)

    def get(self, url, **kwargs):
        self.polite_sleep()
        resp = self.session.get(url, timeout=15, **kwargs)
        resp.raise_for_status()
        return resp

    @abstractmethod
    def fetch(self, keyword: str) -> list[dict]:
        """
        回傳 list of dict，每筆包含：
        {
            "raw_title": str,
            "price": float | None,
            "unit": str,          # kg / 100g / lb
            "stock_status": str,  # 現貨 / 預購 / 缺貨
            "source_url": str,
            "supplier_name": str,
            "supplier_type": str,
            # 以下選填（能解析就填）
            "origin": str,
            "farm": str,
            "process": str,
            "variety": str,
        }
        """
        ...

    def run(self, keyword: str) -> list[dict]:
        try:
            results = self.fetch(keyword)
            logger.info(f"[{self.source_name}] '{keyword}' → {len(results)} 筆")
            return results
        except Exception as e:
            logger.error(f"[{self.source_name}] 錯誤：{e}")
            return []
