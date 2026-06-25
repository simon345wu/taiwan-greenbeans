"""
db.py — 資料庫初始化與常用操作
使用 SQLite，無需額外伺服器
"""

import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).parent / "greenbeans.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """建立所有資料表（初次執行）"""
    with get_conn() as conn:
        conn.executescript("""
        -- 供應商
        CREATE TABLE IF NOT EXISTS suppliers (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL UNIQUE,
            type        TEXT CHECK(type IN ('大型貿易商','小型貿易商','平行進口','未知')) DEFAULT '未知',
            website     TEXT,
            contact     TEXT,
            note        TEXT,
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        );

        -- 生豆基本資訊
        CREATE TABLE IF NOT EXISTS beans (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL UNIQUE, -- 中文名稱（唯一鍵，用於去重）
            english_name  TEXT,               -- 英文名稱
            origin        TEXT,               -- 產地國
            region        TEXT,               -- 產區
            farm          TEXT,               -- 莊園
            variety       TEXT,               -- 品種
            process       TEXT,               -- 處理法
            crop_year     TEXT,               -- 批次年份
            grade         TEXT,               -- 等級
            screen_size   TEXT,               -- 目數/規格
            altitude      TEXT,               -- 海拔
            flavor_notes  TEXT,               -- 參考風味
            packaging     TEXT,               -- 包裝方式
            description   TEXT,               -- 產品說明
            created_at    TEXT DEFAULT (datetime('now','localtime')),
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        );

        -- 價格上架紀錄（同一豆款可有多筆，跨供應商跨時間）
        CREATE TABLE IF NOT EXISTS listings (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            bean_id      INTEGER REFERENCES beans(id),
            supplier_id  INTEGER REFERENCES suppliers(id),
            price        REAL,
            unit         TEXT DEFAULT 'kg',
            currency     TEXT DEFAULT 'TWD',
            min_order    TEXT,
            stock_status TEXT DEFAULT '未知',
            source_url   TEXT,
            raw_title    TEXT,
            scraped_at   TEXT DEFAULT (datetime('now','localtime'))
        );

        -- 爬蟲執行日誌
        CREATE TABLE IF NOT EXISTS scrape_log (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            source         TEXT,
            status         TEXT,
            records_found  INTEGER DEFAULT 0,
            error_msg      TEXT,
            run_at         TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE INDEX IF NOT EXISTS idx_listings_bean     ON listings(bean_id);
        CREATE INDEX IF NOT EXISTS idx_listings_supplier ON listings(supplier_id);
        CREATE INDEX IF NOT EXISTS idx_listings_scraped  ON listings(scraped_at);
        """)
    # 舊版資料庫升級：補新欄位（ALTER TABLE 若欄位已存在會報錯，故用 try/except）
    new_cols = [
        ("english_name", "TEXT"),
        ("screen_size",  "TEXT"),
        ("altitude",     "TEXT"),
        ("flavor_notes", "TEXT"),
        ("packaging",    "TEXT"),
        ("description",  "TEXT"),
    ]
    with get_conn() as conn:
        for col, col_type in new_cols:
            try:
                conn.execute(f"ALTER TABLE beans ADD COLUMN {col} {col_type}")
            except Exception:
                pass  # 欄位已存在，忽略
    print(f"[db] 資料庫已初始化：{DB_PATH}")


# ── 供應商 ──────────────────────────────────────────────
def upsert_supplier(name, type_="未知", website=None, contact=None, note=None) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO suppliers(name,type,website,contact,note)
               VALUES(?,?,?,?,?)
               ON CONFLICT(name) DO UPDATE SET
                   type=excluded.type, website=excluded.website,
                   contact=excluded.contact, note=excluded.note
               RETURNING id""",
            (name, type_, website, contact, note)
        )
        return cur.fetchone()[0]


def list_suppliers():
    with get_conn() as conn:
        return conn.execute("SELECT * FROM suppliers ORDER BY type, name").fetchall()


# ── 生豆 ────────────────────────────────────────────────
def upsert_bean(name, english_name=None, origin=None, region=None, farm=None,
                variety=None, process=None, crop_year=None, grade=None,
                screen_size=None, altitude=None, flavor_notes=None,
                packaging=None, description=None) -> int:
    """同名豆款只保留一筆，重複爬時更新欄位（有值才覆蓋，不覆蓋空值）"""
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO beans(name,english_name,origin,region,farm,variety,process,
                                 crop_year,grade,screen_size,altitude,flavor_notes,
                                 packaging,description)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(name) DO UPDATE SET
                   english_name  = COALESCE(excluded.english_name,  english_name),
                   origin        = COALESCE(excluded.origin,        origin),
                   region        = COALESCE(excluded.region,        region),
                   farm          = COALESCE(excluded.farm,          farm),
                   variety       = COALESCE(excluded.variety,       variety),
                   process       = COALESCE(excluded.process,       process),
                   crop_year     = COALESCE(excluded.crop_year,     crop_year),
                   grade         = COALESCE(excluded.grade,         grade),
                   screen_size   = COALESCE(excluded.screen_size,   screen_size),
                   altitude      = COALESCE(excluded.altitude,      altitude),
                   flavor_notes  = COALESCE(excluded.flavor_notes,  flavor_notes),
                   packaging     = COALESCE(excluded.packaging,     packaging),
                   description   = COALESCE(excluded.description,   description),
                   updated_at    = datetime('now','localtime')
               RETURNING id""",
            (name, english_name, origin, region, farm, variety, process,
             crop_year, grade, screen_size, altitude, flavor_notes,
             packaging, description)
        )
        return cur.fetchone()[0]


# 保留舊名稱作為別名，避免舊呼叫出錯
insert_bean = upsert_bean


def search_beans(keyword: str):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM beans WHERE name LIKE ? OR origin LIKE ? OR farm LIKE ?",
            (f"%{keyword}%",) * 3
        ).fetchall()


# ── 上架紀錄 ────────────────────────────────────────────
def insert_listing(bean_id, supplier_id, price=None, unit="kg",
                   currency="TWD", min_order=None, stock_status="未知",
                   source_url=None, raw_title=None):
    """
    只有在價格或庫存狀態與上一筆不同時才新增。
    這樣重複爬時不會產生重複紀錄，但價格/庫存變動會被記錄下來（歷史追蹤）。
    """
    with get_conn() as conn:
        # 查詢同一豆款 × 同一供應商的最新一筆
        last = conn.execute(
            """SELECT price, stock_status FROM listings
               WHERE bean_id=? AND supplier_id=?
               ORDER BY scraped_at DESC LIMIT 1""",
            (bean_id, supplier_id)
        ).fetchone()

        if last:
            same_price = (last["price"] == price) or (last["price"] is None and price is None)
            same_stock = last["stock_status"] == stock_status
            if same_price and same_stock:
                return  # 沒有變化，略過

        conn.execute(
            """INSERT INTO listings
               (bean_id,supplier_id,price,unit,currency,min_order,
                stock_status,source_url,raw_title)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (bean_id, supplier_id, price, unit, currency,
             min_order, stock_status, source_url, raw_title)
        )


def get_latest_prices(keyword: str):
    """搜尋某豆款最新各供應商報價"""
    with get_conn() as conn:
        return conn.execute("""
            SELECT b.name, s.name AS supplier, s.type,
                   l.price, l.unit, l.currency, l.stock_status, l.scraped_at
            FROM listings l
            JOIN beans b ON b.id = l.bean_id
            JOIN suppliers s ON s.id = l.supplier_id
            WHERE b.name LIKE ?
            ORDER BY l.scraped_at DESC
        """, (f"%{keyword}%",)).fetchall()


# ── 日誌 ────────────────────────────────────────────────
def log_scrape(source, status, records=0, error=None):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO scrape_log(source,status,records_found,error_msg) VALUES(?,?,?,?)",
            (source, status, records, error)
        )


if __name__ == "__main__":
    init_db()
