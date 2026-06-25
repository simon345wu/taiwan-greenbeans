"""
cli.py — 簡易命令列查詢介面

用法：
  python cli.py search 耶加雪菲      # 搜尋豆款價格
  python cli.py suppliers            # 列出所有供應商
  python cli.py log                  # 最近爬蟲執行紀錄
  python cli.py export               # 匯出 CSV
"""

import sys
import csv
import db
from pathlib import Path


def search(keyword: str):
    rows = db.get_latest_prices(keyword)
    if not rows:
        print(f"找不到「{keyword}」的相關紀錄")
        return
    print(f"\n{'豆款':<30} {'供應商':<20} {'類型':<10} {'價格':>8} {'單位':<5} {'庫存':<6} {'更新時間'}")
    print("-" * 100)
    for r in rows:
        price_str = f"{r['price']:,.0f}" if r["price"] else "未知"
        print(f"{r['name'][:28]:<30} {r['supplier'][:18]:<20} {r['type']:<10} "
              f"{price_str:>8} {r['unit']:<5} {r['stock_status']:<6} {r['scraped_at'][:16]}")


def list_suppliers():
    rows = db.list_suppliers()
    if not rows:
        print("尚無供應商資料")
        return
    print(f"\n{'名稱':<25} {'類型':<12} {'網站'}")
    print("-" * 70)
    for r in rows:
        print(f"{r['name'][:23]:<25} {r['type']:<12} {r['website'] or '-'}")


def show_log(limit=20):
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM scrape_log ORDER BY run_at DESC LIMIT ?", (limit,)
        ).fetchall()
    if not rows:
        print("尚無爬蟲執行紀錄")
        return
    print(f"\n{'來源':<15} {'狀態':<8} {'筆數':>6} {'執行時間'}")
    print("-" * 55)
    for r in rows:
        err = f"  ⚠ {r['error_msg'][:40]}" if r["error_msg"] else ""
        print(f"{r['source']:<15} {r['status']:<8} {r['records_found']:>6}  {r['run_at'][:16]}{err}")


def export_csv(out_path="greenbeans_export.csv"):
    with db.get_conn() as conn:
        rows = conn.execute("""
            SELECT b.name, b.origin, b.region, b.farm, b.variety, b.process,
                   b.crop_year, b.grade,
                   s.name AS supplier, s.type AS supplier_type,
                   l.price, l.unit, l.currency, l.stock_status,
                   l.source_url, l.scraped_at
            FROM listings l
            JOIN beans b ON b.id = l.bean_id
            JOIN suppliers s ON s.id = l.supplier_id
            ORDER BY l.scraped_at DESC
        """).fetchall()
    path = Path(out_path)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["豆款名稱","產地","產區","莊園","品種","處理法",
                         "批次年份","等級","供應商","供應商類型",
                         "價格","單位","幣別","庫存","來源網址","爬取時間"])
        writer.writerows(rows)
    print(f"✅ 已匯出 {len(rows)} 筆 → {path.resolve()}")


COMMANDS = {
    "search": (search, "search <關鍵字>  搜尋豆款最新報價"),
    "suppliers": (list_suppliers, "suppliers       列出所有供應商"),
    "log": (show_log, "log             最近爬蟲執行紀錄"),
    "export": (export_csv, "export          匯出全部資料為 CSV"),
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("用法：python cli.py <指令> [參數]\n")
        print("可用指令：")
        for _, (_, desc) in COMMANDS.items():
            print(f"  {desc}")
        sys.exit(0)

    cmd = sys.argv[1]
    fn, _ = COMMANDS[cmd]
    args = sys.argv[2:]
    fn(*args) if args else fn()


if __name__ == "__main__":
    main()
