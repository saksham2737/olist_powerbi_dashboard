# Power BI build guide: Olist E-commerce Performance & Delivery Experience

This guide takes you from the clean CSVs to a finished 4-page report. Plan for about one week of evenings:

| Day | Work | Time |
|---|---|---|
| 1 | Run the Python and SQL scripts, read the SQL results, load the data into Power BI, build the model | 2–3 h |
| 2 | Add the DAX measures, then build Page 1 (Executive Overview) | 2–3 h |
| 3 | Page 2 (Sales & Categories) and Page 3 (Delivery Operations) | 3 h |
| 4 | Page 4 (Customer Experience), tooltips, drill-through and bookmarks | 2–3 h |
| 5 | Polish, check the numbers against the table at the end, take screenshots, push to GitHub | 2 h |

You need Power BI Desktop (free, Windows, from the Microsoft Store) and Python 3.10+ with pandas.

---

## Step 0: Run the pipeline yourself (Day 1, 30 min)

The clean CSVs are already in `data/clean/`, but run the scripts once so that you can explain every step in an interview.

```bash
pip install -r requirements.txt
python scripts/00_download_data.py --out data/raw            # 8 raw tables, ~120 MB
python scripts/01_clean_transform.py --raw data/raw --out data/clean
python scripts/02_load_sqlite.py --clean data/clean --db olist_dw.db --sql sql
```

Read `data/clean/data_quality_log.csv` and `sql/02_analysis_results.txt`. Those two files are your interview story: what was messy, and what the data says.

**Things the cleaning script fixed (know these):**
- `customer_id` is a new ID on every order. The real person is `customer_unique_id`, so 99,441 customer rows collapse to 96,096 customers. Without this, the repeat customer rate would show as 0%.
- Some orders have several payment rows (card plus voucher). They are summed to one row per order, and the largest method is the "main" payment type.
- 551 orders had more than one review. The latest one is kept.
- 610 products have no category ("Unknown"), and 2 categories were missing from Olist's translation file.
- 775 orders have no items (mostly canceled). They stay in `fact_orders` with revenue 0.
- 2016 (about 330 orders) and Sep–Oct 2018 (20 orders) are partial months. They are flagged with `in_analysis_window = 0` rather than deleted.
- "Late" means the order arrived on a later calendar day than the estimated delivery date.

---

## Step 1: Load and model (Day 1, 1–2 h)

1. **Get Data → Text/CSV** and load all six files from `data/clean/`: `fact_sales`, `fact_orders`, `dim_customer`, `dim_product`, `dim_seller`, `dim_date`. Choose **Transform Data** instead of Load.
2. In Power Query, check the column types:
   - All `*_date` and `date` columns: **Date**.
   - `item_price`, `item_freight`, `item_revenue`, `order_value`, `payment_value`, `lifetime_value`: **Fixed decimal number**.
   - `*_days`, `*_hours`: **Decimal number**. Flags (`is_*`), `review_score`, counts: **Whole number**.
   - `customer_zip_code_prefix`, `seller_zip_code_prefix`: **Text** (they are codes, not numbers).
3. Close & Apply. Go to **Model view** and create these relationships (all **many-to-one, single direction**):

   | From (many) | To (one) |
   |---|---|
   | `fact_sales[purchase_date]` | `dim_date[date]` |
   | `fact_sales[product_id]` | `dim_product[product_id]` |
   | `fact_sales[seller_id]` | `dim_seller[seller_id]` |
   | `fact_sales[customer_unique_id]` | `dim_customer[customer_unique_id]` |
   | `fact_orders[purchase_date]` | `dim_date[date]` |
   | `fact_orders[customer_unique_id]` | `dim_customer[customer_unique_id]` |

   Delete any relationship Power BI auto-detected that is not in this table.
4. Select `dim_date` → **Table tools → Mark as date table** → column `date`.
5. Sort-by columns (Column tools → Sort by column): `dim_date[month_name]` by `month_number`, `dim_date[weekday_name]` by `weekday_number`.
6. Data categories (Column tools → Data category): `dim_customer[map_location]` and `dim_seller[map_location]` → **Place**. `customer_state` / `seller_state` → **State or Province**.
7. Hide the ID and key columns in the fact tables from report view (right-click → Hide in report view). This keeps the field list clean.
8. **View → Themes → Browse for themes** → `theme/olist_theme.json`.

**Why two fact tables?** Revenue is per item (one order can have several products from several sellers), but delivery and reviews are per order. Keeping both grains avoids double-counting delivery times when an order has three items. This is a good interview answer about grain.

**Report-level filter (important):** in the Filters pane, under *Filters on all pages*, add `dim_date[date]` with an advanced filter *is on or after 1/1/2017 and is on or before 8/31/2018*. Both fact tables are filtered through `dim_date`, so every page uses the same 20 full months.

---

## Step 2: DAX measures (Day 2, 1 h)

1. **Home → Enter data** → name the table `_Measures` → Load. (Delete its default column after adding your first measure. The table then moves to the top of the field list.)
2. Open `dax/measures.dax`. Create each measure with **New measure**, paste it, and set the format given in its `[Format]` comment.
3. Before building pages, drop a few cards on a blank page and check them against the table at the end of this guide. If Revenue shows R$ 13,449,530 and Late Delivery % shows 6.8%, your model is right.

Organise the measures into display folders (Model view → select measure → Properties → Display folder): `1 Sales`, `2 Time`, `3 Category & Seller`, `4 Delivery`, `5 Experience`, `6 Loyalty`, `7 Titles`.

---

## Step 3: Build the pages

Canvas: 16:9, page background from the theme. Put a narrow header band on each page with the page title, and a slicer panel on the left: **Year-Month (between slicer on `dim_date[date]`)**, **Region (`dim_customer[region]`)**, **Category (`dim_product[category]`, dropdown with search)**. Sync slicers across all pages (View → Sync slicers).

> **Which slicers filter what:** date and customer slicers filter both fact tables. Product and seller slicers only filter `fact_sales` (orders can contain several products and sellers, so `fact_orders` has no link to them). That is why there are two versions of some measures: use **Late Item %** and **Avg Review (Product)** next to sellers or categories, and **Late Delivery %** and **Avg Review Score** next to dates, states and delivery status. Expect this question in an interview.

### Page 1: Executive Overview (Day 2)
*Question it answers: How is the business doing?*
- **KPI cards (row of 6):** Revenue, Orders, Avg Order Value, Customers, On-Time Delivery %, Avg Review Score. Use the new Card visual with a reference label: Revenue YoY % under Revenue.
- **Line + column chart:** X = `dim_date[year_month]`, columns = Revenue, line = Orders. Add Revenue 3M Moving Avg as a second line (dashed).
- **Filled map or Azure map:** location = `dim_customer[map_location]`, colour saturation = Revenue. Tooltip: Orders, Avg Delivery Days, Late Delivery %.
- **Bar chart:** Top 10 categories by Revenue (Filters pane → Top N = 10 by Revenue).
- **Donut:** order count by `fact_orders[payment_type]` (Values = `fact_orders[order_id]`, set to *Count*). Credit card is about 75%.
- **Page title** (text box or card): use the `Title Overview` measure so the title updates with slicers.

### Page 2: Sales & Categories (Day 3)
*Question: Where does the revenue come from, and how concentrated is it?*
- **Matrix:** rows = `dim_product[category]`, values = Revenue, Revenue Share %, Orders, Avg Order Value, Avg Review (Product), Category Rank. Apply data bars to Revenue and a background colour scale to Avg Review (Product): red low, green high.
- **Line chart:** Revenue and Revenue PY by `dim_date[month_name]` with `dim_date[year]` as legend. Shows 2018 vs 2017.
- **Pareto chart of sellers:** line and clustered column chart, X = `dim_seller[seller_id]` (sorted by Revenue, descending), columns = Revenue, line = Seller Cumulative Revenue %. Hide the X axis labels. Add a card with **Top 20% Sellers Revenue Share** (≈ 82.5%).
- **Column chart:** Revenue by `dim_date[weekday_name]`, and a second with order count (`fact_orders[order_id]`, Count) by `fact_orders[purchase_hour]` (when do people shop?).
- **Decomposition tree:** Analyze = Revenue, Explain by = region → state → category → seller. A good live demo in an interview.

### Page 3: Delivery Operations (Day 3)
*Question: Are we delivering on time, and where do delays come from?*
- **KPI cards:** Delivered Orders, On-Time Delivery %, Late Delivery %, Avg Delivery Days, Avg Promised Days, Avg Days Late (late orders).
- **Line chart:** Late Delivery % by `dim_date[year_month]`. Add a constant line at the overall average (Analytics pane). The spikes in Nov 2017 (Black Friday, 12.4%) and Feb–Mar 2018 (14–19%) stand out.
- **Bar chart:** Late Delivery % by `dim_customer[customer_state]`, coloured with the `Color Late %` measure (Format → Bars → Colour → fx → Field value). Alagoas, Maranhão and Sergipe are the worst. São Paulo and Paraná are the best.
- **Clustered bar:** for on-time vs late orders (legend = `fact_orders[delivery_status]`), compare Avg Seller Handling Days and Avg Carrier Transit Days. The main delay is carrier transit (27.9 vs 8.0 days), not the seller.
- **Scatter chart:** each point = customer state, X = Avg Promised Days, Y = Avg Delivery Days, size = Delivered Orders. The states far from the diagonal have the most buffer.
- **Table (the "seller watchlist"):** `dim_seller[seller_id]`, `seller_state`, Revenue, Orders, Late Item %, Avg Review (Product). Filter to sellers with Orders ≥ 50 and sort by Late Item % descending, so managers can see who is high revenue but often late. Use Late Item % here because sellers are linked to `fact_sales` only.

### Page 4: Customer Experience (Day 4)
*Question: What drives bad reviews, and do customers come back?*
- **Headline column chart:** Avg Review Score by `fact_orders[delivery_status]` (On time 4.29 → Late 1–7 days 2.71 → Late 8+ days 1.70). Use the `Title Review Gap` measure as the chart title.
- **100% stacked bar:** `fact_orders[review_bucket]` by `delivery_status`.
- **Cards:** Negative Review %, Late Share of Negative Reviews (≈ 32.6%, while only 6.8% of orders are late), Repeat Customer Rate % (≈ 3.1%), Avg Customer Lifetime Value.
- **Key Influencers visual (AI visual):** Analyze = `fact_orders[review_bucket]`, "What influences it to be Negative (1-2)", Explain by = `is_late`, `days_late`, `delivery_days`, `item_count`, `seller_count`, `freight_value`, `payment_type`, `dim_customer[region]`. It confirms that late delivery and multi-seller orders drive bad reviews.
- **Matrix (cohort view):** rows = `dim_customer[cohort_month]`, values = count of customers and Repeat Customer Rate %. It shows that retention is low in every cohort, which is a growth opportunity.

### Interactivity and polish (Day 4–5)
- **Drill-through page "Seller Detail":** add `dim_seller[seller_id]` to the drill-through well. Show the seller's revenue trend, categories, Late Item %, Avg Review (Product). Right-click any seller anywhere → Drill through.
- **Report page tooltip:** a small page (Canvas type: Tooltip) with Revenue, Orders, Late Delivery %, Avg Review Score. Set it as the tooltip on the map and the state bar chart.
- **Bookmarks + buttons:** a "Reset filters" button (bookmark that clears slicers) and page navigation buttons in the header.
- **Titles that say the finding**, not just the metric: "Late orders score 2 stars lower", "Top 20% of sellers make 82% of revenue", "Carrier transit, not seller handling, causes most delays".
- Turn off gridlines you do not need, align visuals (Format → Align), and use the same card style on every page.

---

## Step 4: Publish and share (Day 5)
1. **Screenshots:** File → Export → PDF, plus one PNG per page into `docs/screenshots/` (`01_overview.png`, …). The README links to them.
2. **Power BI Service (optional):** a work or school account is needed to publish. Your university Microsoft 365 account may work. If you publish, use *Publish to web* only because the data is public, and put the link in the README.
3. **GitHub:** create a public repo, for example `olist-powerbi-dashboard`, and push this folder plus `olist_dashboard.pbix`. The `.gitignore` already excludes the raw data and the SQLite database. The `.pbix` is about 15–25 MB, which is under GitHub's 100 MB limit.
4. Optional, but worth it for Deloitte: complete the free **PL-300 (Power BI Data Analyst)** learning path on Microsoft Learn and add the badge to LinkedIn.

---

## Numbers to check your work against

All numbers use the report filter (Jan 2017 – Aug 2018) and exclude canceled/unavailable orders for sales metrics. They come from `sql/02_analysis_results.txt`.

| Measure | Expected value |
|---|---|
| Revenue | R$ 13,449,530 |
| Orders | 97,905 |
| Avg Order Value | R$ 137.37 |
| Customers | 94,703 |
| Freight % of Revenue | 16.6% |
| Revenue Jan–Aug 2018 vs Jan–Aug 2017 | R$ 7.34M vs R$ 3.08M (+138%) |
| Best month | Nov 2017, R$ 1.00M (+52% MoM, Black Friday) |
| Top category | Health Beauty, R$ 1.25M (9.3%) |
| Top 20% Sellers Revenue Share | 82.5% |
| Delivered Orders / Late Orders | 96,204 / 6,532 |
| Late Delivery % | 6.8% |
| Avg Delivery Days / Avg Promised Days | 12.5 / 23.7 |
| Avg Review: on time / late 1–7 days / late 8+ days | 4.29 / 2.71 / 1.70 |
| Review Gap (On Time − Late) | 2.02 |
| Negative Review % | 14.6% |
| Late Share of Negative Reviews | 32.6% |
| Repeat Customer Rate % (all time) | 3.12% |
| Worst / best state for late delivery | AL 21.5% / PR 4.1% (states with ≥ 100 orders; AM and RO are lower but small) |

If your number is off, check these first: the report-level date filter, the `is_canceled = 0` condition, and the relationship directions.

---

## Interview questions to prepare

- *Why a star schema, and why two fact tables?* Grain: items for revenue, orders for delivery and reviews.
- *Why `customer_unique_id`?* `customer_id` is generated per order, so using it would hide every repeat customer.
- *What is the difference between `SUM` and `SUMX`, or between `ALL` and `ALLSELECTED`?* See `Revenue Share %` and `Seller Cumulative Revenue %`.
- *How does `SAMEPERIODLASTYEAR` work, and why must the date table be marked?*
- *What would you recommend to the business?* (1) Hold carriers in the Northeast to an SLA, or pad the promised date there, because late delivery costs about 2 review stars. (2) Plan carrier capacity before Black Friday, when the late rate tripled. (3) Since 97% of customers buy only once, a retention programme (vouchers after first delivery) is the largest growth lever. (4) Manage the top 20% of sellers (82% of revenue) as key accounts.
