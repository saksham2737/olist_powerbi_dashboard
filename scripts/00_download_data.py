"""
00_download_data.py
Downloads the raw Olist Brazilian E-commerce tables from Olist's public GitHub repo
(the same dataset published on Kaggle as "Brazilian E-Commerce Public Dataset by Olist").

Usage:
    python scripts/00_download_data.py --out data/raw
"""
import argparse
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets/"
FILES = [
    "olist_customers_dataset", "olist_order_items_dataset", "olist_order_payments_dataset",
    "olist_order_reviews_dataset", "olist_orders_dataset", "olist_products_dataset",
    "olist_sellers_dataset", "product_category_name_translation",
]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("data/raw"))
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        dest = out / f"{f}.csv"
        urllib.request.urlretrieve(BASE + f + ".csv", dest)
        print(f"downloaded {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
