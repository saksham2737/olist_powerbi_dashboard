"""
01_clean_transform.py
Cleans the raw Olist Brazilian E-commerce tables and reshapes them into a star schema
for Power BI.

Usage:
    python scripts/01_clean_transform.py --raw data/raw --out data/clean

Output (data/clean/):
    fact_sales.csv    one row per order item  (grain: order_id + order_item_id)
    fact_orders.csv   one row per order       (grain: order_id)
    dim_customer.csv  one row per real customer (customer_unique_id)
    dim_product.csv   one row per product
    dim_seller.csv    one row per seller
    dim_date.csv      one row per calendar day
    data_quality_log.csv  what was fixed and how many rows it touched
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# Brazilian state code -> (state name, macro-region). Used for maps and regional analysis.
STATES = {
    "AC": ("Acre", "North"), "AL": ("Alagoas", "Northeast"), "AP": ("Amapa", "North"),
    "AM": ("Amazonas", "North"), "BA": ("Bahia", "Northeast"), "CE": ("Ceara", "Northeast"),
    "DF": ("Distrito Federal", "Central-West"), "ES": ("Espirito Santo", "Southeast"),
    "GO": ("Goias", "Central-West"), "MA": ("Maranhao", "Northeast"),
    "MT": ("Mato Grosso", "Central-West"), "MS": ("Mato Grosso do Sul", "Central-West"),
    "MG": ("Minas Gerais", "Southeast"), "PA": ("Para", "North"), "PB": ("Paraiba", "Northeast"),
    "PR": ("Parana", "South"), "PE": ("Pernambuco", "Northeast"), "PI": ("Piaui", "Northeast"),
    "RJ": ("Rio de Janeiro", "Southeast"), "RN": ("Rio Grande do Norte", "Northeast"),
    "RS": ("Rio Grande do Sul", "South"), "RO": ("Rondonia", "North"), "RR": ("Roraima", "North"),
    "SC": ("Santa Catarina", "South"), "SP": ("Sao Paulo", "Southeast"), "SE": ("Sergipe", "Northeast"),
    "TO": ("Tocantins", "North"),
}
# Two categories are missing from Olist's translation file.
EXTRA_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_and_food_preparers",
}
# Full months with reliable volume. 2016 has only ~330 orders and Sep/Oct 2018 are a cut-off tail.
WINDOW_START, WINDOW_END = "2017-01-01", "2018-08-31"

log = []


def note(step, rows, detail):
    log.append({"step": step, "rows_affected": int(rows), "detail": detail})
    print(f"[{step}] {rows:,} rows: {detail}")


def nice(text: pd.Series) -> pd.Series:
    """'sao paulo' -> 'Sao Paulo', 'health_beauty' -> 'Health Beauty'."""
    return text.fillna("unknown").str.replace("_", " ").str.strip().str.title()


def main(raw: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    rd = lambda name, **kw: pd.read_csv(raw / f"{name}.csv", **kw)

    orders = rd("olist_orders_dataset")
    items = rd("olist_order_items_dataset")
    pays = rd("olist_order_payments_dataset")
    reviews = rd("olist_order_reviews_dataset")
    customers = rd("olist_customers_dataset")
    products = rd("olist_products_dataset")
    sellers = rd("olist_sellers_dataset")
    trans = rd("product_category_name_translation", encoding="utf-8-sig")

    # ---------- Orders ----------
    ts_cols = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
               "order_delivered_customer_date", "order_estimated_delivery_date"]
    for c in ts_cols:
        orders[c] = pd.to_datetime(orders[c], errors="coerce")

    bad = (orders.order_status == "delivered") & orders.order_delivered_customer_date.isna()
    note("orders", bad.sum(), "status 'delivered' but no delivery date: delivery metrics left blank")
    bad2 = orders.order_delivered_customer_date < orders.order_purchase_timestamp
    note("orders", bad2.sum(), "delivery date before purchase date: delivery date set to blank")
    orders.loc[bad2, "order_delivered_customer_date"] = pd.NaT

    # ---------- Customers: one row per real person ----------
    # customer_id is per-order in Olist; customer_unique_id identifies the actual person.
    cust_orders = orders.merge(customers, on="customer_id", how="left")
    note("customers", len(customers) - customers.customer_unique_id.nunique(),
         "customer_id rows collapsed into customer_unique_id (same person, several orders)")

    # ---------- Payments: many rows per order -> one ----------
    nd = pays.payment_type == "not_defined"
    note("payments", nd.sum(), "dropped payment rows with type 'not_defined'")
    pays = pays[~nd]
    pay_main = (pays.sort_values("payment_value", ascending=False)
                    .drop_duplicates("order_id")[["order_id", "payment_type", "payment_installments"]])
    pay_tot = pays.groupby("order_id", as_index=False).agg(
        payment_value=("payment_value", "sum"), payment_methods_used=("payment_type", "nunique"))
    pay_o = pay_tot.merge(pay_main, on="order_id")
    pay_o["payment_type"] = nice(pay_o.payment_type)

    # ---------- Reviews: keep the latest review per order ----------
    reviews["review_answer_timestamp"] = pd.to_datetime(reviews.review_answer_timestamp)
    n = len(reviews)
    reviews = reviews.sort_values("review_answer_timestamp").drop_duplicates("order_id", keep="last")
    note("reviews", n - len(reviews), "duplicate reviews for the same order: kept the latest")
    reviews["has_comment"] = reviews.review_comment_message.notna().astype(int)
    rev_o = reviews[["order_id", "review_score", "has_comment"]]

    # ---------- Items ----------
    items_o = items.groupby("order_id", as_index=False).agg(
        item_count=("order_item_id", "count"), items_value=("price", "sum"),
        freight_value=("freight_value", "sum"), seller_count=("seller_id", "nunique"))
    no_items = ~orders.order_id.isin(items.order_id)
    note("orders", no_items.sum(), "orders with no items (mostly canceled/unavailable): kept in fact_orders, revenue = 0")

    # ---------- fact_orders ----------
    fo = cust_orders[["order_id", "customer_unique_id", "order_status"] + ts_cols].copy()
    fo = fo.merge(items_o, on="order_id", how="left").merge(pay_o, on="order_id", how="left") \
           .merge(rev_o, on="order_id", how="left")
    fo[["item_count", "items_value", "freight_value", "seller_count"]] = \
        fo[["item_count", "items_value", "freight_value", "seller_count"]].fillna(0)
    fo["order_value"] = (fo.items_value + fo.freight_value).round(2)
    fo["order_status"] = nice(fo.order_status)
    fo["purchase_date"] = fo.order_purchase_timestamp.dt.date
    fo["purchase_hour"] = fo.order_purchase_timestamp.dt.hour
    day = pd.Timedelta(days=1)
    fo["delivery_days"] = ((fo.order_delivered_customer_date - fo.order_purchase_timestamp) / day).round(1)
    fo["promised_days"] = ((fo.order_estimated_delivery_date - fo.order_purchase_timestamp) / day).round(1)
    fo["approval_hours"] = ((fo.order_approved_at - fo.order_purchase_timestamp) / pd.Timedelta(hours=1)).round(1)
    fo["seller_to_carrier_days"] = ((fo.order_delivered_carrier_date - fo.order_approved_at) / day).round(1)
    fo["carrier_to_customer_days"] = ((fo.order_delivered_customer_date - fo.order_delivered_carrier_date) / day).round(1)
    delivered = fo.order_delivered_customer_date.notna()
    # Estimated date has no time part, so "late" = delivered on a later calendar day than promised.
    late_by = (fo.order_delivered_customer_date.dt.normalize() - fo.order_estimated_delivery_date) / day
    fo["is_delivered"] = delivered.astype(int)
    fo["is_late"] = np.where(delivered, (late_by > 0).astype(int), np.nan)
    fo["days_late"] = np.where(delivered, late_by.clip(lower=0), np.nan)
    fo["delivery_status"] = np.select(
        [~delivered, late_by <= 0, late_by <= 7],
        ["Not delivered", "On time", "Late 1-7 days"], "Late 8+ days")
    fo["is_canceled"] = fo.order_status.isin(["Canceled", "Unavailable"]).astype(int)
    fo["review_bucket"] = pd.cut(fo.review_score, [0, 2, 3, 5], labels=["Negative (1-2)", "Neutral (3)", "Positive (4-5)"])
    fo["in_analysis_window"] = fo.order_purchase_timestamp.between(WINDOW_START, WINDOW_END + " 23:59:59").astype(int)
    note("orders", (fo.in_analysis_window == 0).sum(), f"outside {WINDOW_START}..{WINDOW_END} (partial months): flagged, not deleted")

    # Customer order sequence -> new vs repeat
    fo = fo.sort_values("order_purchase_timestamp")
    fo["customer_order_number"] = fo.groupby("customer_unique_id").cumcount() + 1
    fo["customer_type"] = np.where(fo.customer_order_number == 1, "New", "Repeat")

    # ---------- dim_customer ----------
    latest = cust_orders.sort_values("order_purchase_timestamp").drop_duplicates("customer_unique_id", keep="last")
    dc = latest[["customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"]].copy()
    first = fo.groupby("customer_unique_id").agg(first_order_date=("purchase_date", "min"),
                                                 lifetime_orders=("order_id", "count"),
                                                 lifetime_value=("order_value", "sum")).reset_index()
    dc = dc.merge(first, on="customer_unique_id")
    dc["customer_city"] = nice(dc.customer_city)
    dc["state_name"] = dc.customer_state.map(lambda s: STATES[s][0])
    dc["region"] = dc.customer_state.map(lambda s: STATES[s][1])
    dc["map_location"] = dc.state_name + ", Brazil"
    dc["cohort_month"] = pd.to_datetime(dc.first_order_date).dt.to_period("M").dt.to_timestamp().dt.date
    dc["is_repeat_customer"] = (dc.lifetime_orders > 1).astype(int)
    dc["lifetime_value"] = dc.lifetime_value.round(2)

    # ---------- dim_product ----------
    trans = pd.concat([trans, pd.DataFrame(EXTRA_TRANSLATIONS.items(), columns=trans.columns)])
    dp = products.merge(trans, on="product_category_name", how="left")
    note("products", products.product_category_name.isna().sum(), "missing category: set to 'Unknown'")
    note("products", len(EXTRA_TRANSLATIONS), "categories missing from translation file: translated manually")
    dp["category"] = nice(dp.product_category_name_english.fillna("unknown"))
    dp["volume_cm3"] = dp.product_length_cm * dp.product_height_cm * dp.product_width_cm
    dp["weight_band"] = pd.cut(dp.product_weight_g, [-1, 500, 2000, 10000, 1e9],
                               labels=["<0.5 kg", "0.5-2 kg", "2-10 kg", "10+ kg"]).astype(str).replace("nan", "Unknown")
    dp = dp.rename(columns={"product_photos_qty": "photos_qty", "product_weight_g": "weight_g"})
    dp = dp[["product_id", "category", "weight_g", "weight_band", "volume_cm3", "photos_qty"]]

    # ---------- dim_seller ----------
    ds = sellers.copy()
    ds["seller_city"] = nice(ds.seller_city)
    ds["state_name"] = ds.seller_state.map(lambda s: STATES[s][0])
    ds["region"] = ds.seller_state.map(lambda s: STATES[s][1])
    ds["map_location"] = ds.state_name + ", Brazil"

    # ---------- fact_sales (item grain) ----------
    fs = items.merge(fo[["order_id", "customer_unique_id", "purchase_date", "order_status", "is_late",
                         "delivery_status", "review_score", "is_canceled", "in_analysis_window", "customer_type"]],
                     on="order_id", how="left")
    fs["item_revenue"] = (fs.price + fs.freight_value).round(2)
    fs = fs.rename(columns={"price": "item_price", "freight_value": "item_freight"})
    fs = fs[["order_id", "order_item_id", "product_id", "seller_id", "customer_unique_id", "purchase_date",
             "item_price", "item_freight", "item_revenue", "order_status", "delivery_status", "is_late",
             "review_score", "is_canceled", "customer_type", "in_analysis_window"]]

    # ---------- dim_date ----------
    dates = pd.date_range("2016-09-01", "2018-10-31", freq="D")
    dd = pd.DataFrame({"date": dates.date})
    dd["year"] = dates.year
    dd["quarter"] = "Q" + dates.quarter.astype(str)
    dd["month_number"] = dates.month
    dd["month_name"] = dates.strftime("%b")
    dd["year_month"] = dates.strftime("%Y-%m")
    dd["weekday_number"] = dates.weekday + 1
    dd["weekday_name"] = dates.strftime("%a")
    dd["is_weekend"] = (dates.weekday >= 5).astype(int)

    # Whole-number columns that contain blanks: keep them as integers, not 1.0 / 0.0
    for c in ["is_late", "review_score", "payment_installments", "payment_methods_used", "has_comment",
              "item_count", "seller_count"]:
        fo[c] = fo[c].round().astype("Int64")
    for c in ["is_late", "review_score"]:
        fs[c] = fs[c].round().astype("Int64")

    # ---------- write ----------
    fo_cols = ["order_id", "customer_unique_id", "purchase_date", "purchase_hour", "order_status",
               "item_count", "seller_count", "items_value", "freight_value", "order_value", "payment_value",
               "payment_type", "payment_installments", "payment_methods_used", "review_score", "review_bucket",
               "has_comment", "approval_hours", "seller_to_carrier_days", "carrier_to_customer_days",
               "delivery_days", "promised_days", "is_delivered", "is_late", "days_late", "delivery_status",
               "is_canceled", "customer_order_number", "customer_type", "in_analysis_window"]
    tables = {"fact_orders": fo[fo_cols], "fact_sales": fs, "dim_customer": dc, "dim_product": dp,
              "dim_seller": ds, "dim_date": dd}
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
        print(f"wrote {name}.csv  {len(df):,} rows x {df.shape[1]} cols")
    pd.DataFrame(log).to_csv(out / "data_quality_log.csv", index=False)

    # Key integrity checks: every foreign key must exist in its dimension.
    assert fs.product_id.isin(dp.product_id).all()
    assert fs.seller_id.isin(ds.seller_id).all()
    assert fo.customer_unique_id.isin(dc.customer_unique_id).all()
    assert pd.Series(fo.purchase_date).isin(dd.date).all()
    assert fo.order_id.is_unique and dc.customer_unique_id.is_unique and dp.product_id.is_unique
    print("integrity checks passed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("data/raw"))
    ap.add_argument("--out", type=Path, default=Path("data/clean"))
    a = ap.parse_args()
    main(a.raw, a.out)
