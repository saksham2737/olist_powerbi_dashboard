# Olist E-commerce Performance & Delivery Experience Dashboard

## Dashboard

![Overview](01_overview.png)
![Sales](02_sales.png)
![Delivery](03_delivery.png)
![Customers](04_customers.png)

**Power BI · DAX · SQL · Python (pandas) · Star-schema data modelling**

An end-to-end analytics project on ~100,000 real orders from Olist, a Brazilian e-commerce marketplace (2017–2018). Raw transactional tables are cleaned in Python, modelled as a star schema, explored with SQL, and presented in a 4-page interactive Power BI report for a business audience.

**Business question:** *Where does revenue come from, are we delivering on time, and how much do late deliveries cost us in customer satisfaction?*

> 📸 Screenshots: `docs/screenshots/` · 🔗 Live report: *(add the Publish-to-web link if you publish one)*

---

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Late delivery costs about 2 review stars.** On-time orders average 4.29★, orders 1–7 days late 2.71★, and 8+ days late 1.70★. | SQL Q4, report page 4 |
| 2 | **Late orders are 6.8% of deliveries but 32.6% of negative (1–2★) reviews.** | DAX `Late Share of Negative Reviews` |
| 3 | **Delays come from carrier transit, not sellers.** Late orders spend 27.9 days with the carrier vs 8.0 for on-time ones. Seller handling is 5.5 vs 2.6 days. | SQL Q10 |
| 4 | **The Northeast is underserved.** Alagoas (21.5% late), Maranhão (17.5%) and Sergipe (15.3%) vs São Paulo (4.5%) and Paraná (4.1%). | SQL Q5, map |
| 5 | **Peak season breaks logistics.** Black Friday (Nov 2017) lifted revenue 52% month over month, and the late rate tripled to 12.4%. It hit 19% in Mar 2018. | SQL Q2, Q6 |
| 6 | **Revenue is concentrated.** The top 20% of sellers produce 82.5% of revenue (a Pareto pattern). | SQL Q7, Pareto chart |
| 7 | **Customers rarely return.** Only 3.1% of 96,096 customers ever placed a second order. | SQL Q8 |

**Recommendations:** set carrier SLAs, or pad the promised date, for Northeast routes; add carrier capacity before Black Friday; manage the top 20% of sellers as key accounts; and test a post-delivery retention offer, since repeat purchases are the biggest untapped growth lever.

---

## Data

- **Source:** [Olist public dataset](https://github.com/olist/work-at-olist-data), also published on Kaggle as *Brazilian E-Commerce Public Dataset by Olist* (licence CC BY-NC-SA 4.0). It contains real, anonymised orders.
- **Scope:** 99,441 orders, 112,650 order items, 96,096 customers, 3,095 sellers and 32,951 products. The analysis window is Jan 2017 – Aug 2018 (20 full months). Partial months are flagged, not deleted.
- **Currency:** Brazilian Real (R$). Revenue = item price of non-canceled orders. Freight is reported separately.

## Pipeline

```
data/raw (8 relational tables)
   │  scripts/01_clean_transform.py   cleaning, dedup, feature engineering, integrity checks
   ▼
data/clean (star schema CSVs)  ──►  scripts/02_load_sqlite.py + sql/  ──►  SQL analysis (10 queries)
   │
   ▼
Power BI: model, 40+ DAX measures, 4 report pages
```

```bash
pip install -r requirements.txt
python scripts/00_download_data.py --out data/raw
python scripts/01_clean_transform.py --raw data/raw --out data/clean
python scripts/02_load_sqlite.py --clean data/clean --db olist_dw.db --sql sql
```

### Data quality issues handled
| Issue | Fix |
|---|---|
| `customer_id` is regenerated on every order | Modelled customers on `customer_unique_id` (99,441 → 96,096 people) so that repeat customers are visible |
| Several payment rows per order | Summed per order, and kept the largest method as the main payment type |
| 551 orders with duplicate reviews | Kept the latest review |
| 610 products without a category, 2 untranslated categories | "Unknown" and manual translation |
| 775 orders with no items | Kept with revenue 0, so cancellation rates stay correct |
| 8 "delivered" orders with no delivery date | Excluded from delivery metrics only |
| Partial months (2016, Sep–Oct 2018) | Flagged with `in_analysis_window`, filtered at report level |

Every run writes `data/clean/data_quality_log.csv` and asserts referential integrity (every fact key exists in its dimension).

## Data model

Star schema with two fact tables at different grains:

| Table | Grain | Rows | Used for |
|---|---|---|---|
| `fact_sales` | order item | 112,650 | revenue, categories, sellers |
| `fact_orders` | order | 99,441 | delivery times, late %, reviews, payments, new vs repeat |
| `dim_date` | day | 791 | time intelligence (marked date table) |
| `dim_customer` | customer | 96,096 | geography, region, cohort, lifetime value |
| `dim_product` | product | 32,951 | category, weight band |
| `dim_seller` | seller | 3,095 | seller location |

All relationships are one-to-many and single-direction. Delivery and review metrics live at order grain so that multi-item orders are not double-counted.

## Report pages
1. **Executive Overview:** KPI cards with YoY, revenue and orders trend with a 3-month moving average, revenue map, top categories, payment mix.
2. **Sales & Categories:** category matrix with share and rank, 2018 vs 2017 comparison, seller Pareto chart, decomposition tree.
3. **Delivery Operations:** on-time %, late % trend, state ranking, seller handling vs carrier transit, seller watchlist.
4. **Customer Experience:** review score by delivery status, Key Influencers (AI visual) on negative reviews, repeat customer and cohort view.

Also includes drill-through to seller detail, report-page tooltips, bookmarks and dynamic titles.

## DAX highlights
`dax/measures.dax` contains all measures. Examples: time intelligence (`SAMEPERIODLASTYEAR`, `DATEADD`, `TOTALYTD`, `DATESINPERIOD`), ranking (`RANKX`), Pareto analysis (`TOPN` with variables), `ALL` vs `ALLSELECTED` share-of-total, and conditional-format colour measures.

## Repository layout
```
scripts/   00_download_data.py, 01_clean_transform.py, 02_load_sqlite.py
sql/       01_create_star_schema.sql, 02_analysis_queries.sql, 02_analysis_results.txt
dax/       measures.dax
data/clean star-schema CSVs + data_quality_log.csv
theme/     olist_theme.json (Power BI theme)
docs/      BUILD_GUIDE.md, screenshots/
olist_dashboard.pbix
```

## Author
Saksham · B.Tech Computer Science, Dayananda Sagar University
