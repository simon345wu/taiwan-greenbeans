"""
debug_wanyu.py — 診斷萬友咖啡爬蟲為何抓不到商品

執行：python debug_wanyu.py
"""
import re
import requests
from urllib.parse import urljoin
from bs4 import BeautifulSoup

BASE_URL = "https://www.wanyucoffee.com"
URL = BASE_URL + "/products?page=1&sort_by=&order_by=&limit=48"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.wanyucoffee.com/",
}

print(f"[1] 抓取 {URL}")
resp = requests.get(URL, headers=HEADERS, timeout=20)
print(f"    HTTP {resp.status_code}, 回應長度: {len(resp.text)} bytes")

soup = BeautifulSoup(resp.text, "lxml")

# ── 步驟 2：找所有 <a href> ──────────────────────────────
all_a = soup.find_all("a", href=True)
print(f"\n[2] 頁面上共有 <a href> 標籤: {len(all_a)} 個")

# ── 步驟 3：找含 /products/ 的連結 ──────────────────────
product_links = [a for a in all_a if "/products/" in a["href"]]
print(f"\n[3] href 含 /products/ 的連結: {len(product_links)} 個")
for a in product_links[:5]:
    print(f"    href={a['href']!r}")
    print(f"    text={a.get_text(separator=' ', strip=True)[:80]!r}")
    print()

# ── 步驟 4：模擬現有篩選邏輯 ────────────────────────────
print("[4] 模擬篩選邏輯：")
matched = 0
for a in all_a:
    href = a["href"]
    full_url = urljoin(BASE_URL, href)
    path = full_url[len(BASE_URL):]
    if not re.match(r"^/products/[A-Za-z0-9\-]", path):
        continue
    text = a.get_text(separator=" ", strip=True)
    has_price = "NT$" in text
    print(f"    path={path!r:50s}  NT$={'Y' if has_price else 'N'}  text={text[:50]!r}")
    matched += 1
    if matched >= 10:
        print("    ...")
        break

if matched == 0:
    print("    ⚠ 沒有任何連結符合 /products/[A-Za-z0-9-] 格式！")
    print("\n[5] 頁面前 500 字元：")
    print(resp.text[:500])
    print("\n[6] 檢查是否有 JS 渲染的跡象（Angular/Vue template）：")
    tmpl_count = resp.text.count("{{")
    print(f"    '{{{{' 出現次數: {tmpl_count}")
    print("    (如果 > 10 且沒有商品，表示 Shopline 在此 URL 使用 JS 渲染)")

# ── 步驟 5：NT$ 出現次數 ─────────────────────────────────
nt_count = resp.text.count("NT$")
print(f"\n[7] 頁面中 'NT$' 出現次數: {nt_count}")

# ── 步驟 6：嘗試不加 limit 參數 ─────────────────────────
print("\n[8] 改試不帶 limit 的 URL：")
resp2 = requests.get(BASE_URL + "/products", headers=HEADERS, timeout=20)
soup2 = BeautifulSoup(resp2.text, "lxml")
links2 = [a for a in soup2.find_all("a", href=True) if "/products/" in a["href"]]
nt2 = resp2.text.count("NT$")
print(f"    /products → {len(links2)} 個 /products/ 連結，NT$ 出現 {nt2} 次")
