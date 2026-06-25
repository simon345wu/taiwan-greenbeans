"""
scrapers/manual.py — 手動輸入介面

用於沒有網站或需要人工核對的平行進口商、小型貿易商。
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import db


def add_manual():
    print("\n=== 手動新增生豆上架紀錄 ===")

    # 供應商
    supplier_name = input("供應商名稱: ").strip()
    supplier_type = input("供應商類型 [大型貿易商/小型貿易商/平行進口] (Enter=小型貿易商): ").strip() or "小型貿易商"
    supplier_id = db.upsert_supplier(supplier_name, type_=supplier_type)

    # 豆款
    raw_title = input("商品名稱（完整）: ").strip()
    origin    = input("產地國 (可空白): ").strip() or None
    region    = input("產區 (可空白): ").strip() or None
    farm      = input("莊園 (可空白): ").strip() or None
    variety   = input("品種 (可空白): ").strip() or None
    process   = input("處理法 (可空白): ").strip() or None
    crop_year = input("批次年份 (可空白): ").strip() or None
    grade     = input("等級 (可空白): ").strip() or None
    bean_id = db.insert_bean(raw_title, origin, region, farm, variety, process, crop_year, grade)

    # 價格
    price_str = input("價格 (TWD, 可空白): ").strip()
    price = float(price_str) if price_str else None
    unit = input("單位 [kg/100g/lb] (Enter=kg): ").strip() or "kg"
    min_order = input("最小訂購量 (可空白): ").strip() or None
    stock_status = input("庫存狀態 [現貨/預購/缺貨] (Enter=現貨): ").strip() or "現貨"
    source_url = input("來源網址或備註 (可空白): ").strip() or None

    db.insert_listing(bean_id, supplier_id, price=price, unit=unit,
                      min_order=min_order, stock_status=stock_status,
                      source_url=source_url, raw_title=raw_title)

    print(f"\n✅ 已新增：{raw_title}（{supplier_name}）")


if __name__ == "__main__":
    db.init_db()
    add_manual()
