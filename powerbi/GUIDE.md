# Power BI guide: Brightleaf sales dashboard

This guide builds the dashboard in **Power BI Desktop** (free, Windows) from the star-schema CSVs in `powerbi/data/`.
The data is **fictional demo data** for "Brightleaf Home & Garden", an online shop that does not exist.

> Build the dashboard yourself in about 15 minutes with the steps below. The CSVs and DAX measures are ready.

## The data model (star schema)

```mermaid
erDiagram
    fact_sales }o--|| dim_date : date_key
    fact_sales }o--|| dim_product : product_key
    fact_sales }o--|| dim_customer : customer_key
    fact_sales }o--|| dim_channel : channel_key
    fact_sales {
        text order_id
        int line_number
        int date_key
        int customer_key
        int product_key
        int channel_key
        int quantity
        decimal unit_price
        decimal discount
        decimal revenue
        decimal cost
    }
    dim_date {
        int date_key
        date date
        int year
        text quarter
        int month_number
        text month_name
        text year_month
    }
    dim_product {
        int product_key
        text product_name
        text category
        decimal list_price
    }
    dim_customer {
        int customer_key
        text customer_name
        text segment
        text region
        text city
    }
    dim_channel {
        int channel_key
        text channel
    }
```

| File | Rows | What one row is |
|---|---|---|
| `fact_sales.csv` | 1,883 | one order line (product, quantity, revenue, cost) |
| `dim_date.csv` | 731 | one day, 2024-01-01 to 2025-12-31 |
| `dim_product.csv` | 22 | one product with its category and price |
| `dim_customer.csv` | 180 | one fictional customer with segment, region and city |
| `dim_channel.csv` | 3 | Website, Mobile app, Marketplace |

To rebuild the CSVs: `python scripts/make_demo_data.py` (fixed random seed, so the numbers stay the same).

## Steps

### 1. Install and set the import locale
1. Install **Power BI Desktop** from the Microsoft Store (free).
2. Open it and choose **Blank report**.
3. **Important on a German (or other non-English) Windows:** the CSVs use a dot as the decimal sign.
   Go to **File > Options and settings > Options > Current File > Regional Settings** and set
   **Locale for import** to **English (United States)**. Otherwise `18.40` can be read as `1840`.

### 2. Load the five CSV files

| # | Action in Power BI Desktop | Value |
|---|---|---|
| 1 | Home > **Get data** > **Text/CSV** | `powerbi/data/fact_sales.csv` |
| 2 | In the preview window click **Load** | (types are detected automatically) |
| 3 | Repeat 1-2 for each file | `dim_date.csv`, `dim_product.csv`, `dim_customer.csv`, `dim_channel.csv` |

Check in **Table view** that `fact_sales[revenue]` shows decimals like `36.00`, and that `dim_date[date]`
has the type **Date** (Column tools > Data type > Date, if not).

### 3. Create the relationships
Open **Model view**. Power BI may create some relationships automatically. Make sure exactly these four exist
(drag the field from `fact_sales` onto the field with the same name in the dimension table):

| From (many) | To (one) | Cardinality | Cross-filter direction |
|---|---|---|---|
| `fact_sales[date_key]` | `dim_date[date_key]` | Many to one (*:1) | Single |
| `fact_sales[product_key]` | `dim_product[product_key]` | Many to one (*:1) | Single |
| `fact_sales[customer_key]` | `dim_customer[customer_key]` | Many to one (*:1) | Single |
| `fact_sales[channel_key]` | `dim_channel[channel_key]` | Many to one (*:1) | Single |

Delete any other relationship Power BI created.

### 4. Mark the date table and sort the months
1. In **Table view**, select `dim_date`. **Table tools > Mark as date table** > Date column: `date` > OK.
2. Select the column `dim_date[month_name]` > **Column tools > Sort by column** > `month_number`.
3. Hide the key columns from report view (right-click > **Hide in report view**): all `*_key` columns.

### 5. Add the DAX measures
Fastest way (all 17 at once), tested in Power BI Desktop:
1. Open **DAX query view** (left bar, 4th icon). Click in the editor, press **Ctrl+A**, then **Delete**, and check
   the editor is empty (otherwise the paste is appended to the old text).
2. Paste the measures as one query: `DEFINE`, then one line `MEASURE fact_sales[<name>] = <formula>` per measure
   from `powerbi/measures.dax`, and at the end:
   ```
   EVALUATE { [Total Revenue], [Orders], [Average Order Value] }
   ```
3. Click **Run**. You should see 880, 233032.85 and 264.81.
4. Click **Update model with changes (17)** and confirm with **Update model**.

Slower way: select `fact_sales` > **Modeling > New measure**, paste one measure, Enter; repeat 17 times.

> Note: a variable must not be called `LastDate` (that is a DAX function name, the query fails with
> "The syntax for 'LastDate' is incorrect"). `measures.dax` uses `PeriodEnd`.

Formats: in **Model view**, open the **Model** tab of the Data pane > **Measures**, Ctrl+click several measures
and set the format once for all of them in the **Properties** pane:


| Measure | Format |
|---|---|
| Total Revenue, Total Cost, Gross Profit, Average Order Value, Revenue LY, Revenue YTD, Revenue 3M Rolling Avg | Currency (€), 2 decimals |
| Gross Margin %, Revenue YoY %, Average Discount %, Repeat Customer Rate %, Revenue Share % | Percentage, 1 decimal |
| Orders, Units Sold, Customers, Repeat Customers, Product Rank by Revenue | Whole number |

### 6. Build the dashboard page
Rename the page to **Sales overview** (double-click the tab). Canvas: 16:9 (default), which in current
Power BI Desktop is **1920 x 1080**. Exact sizes are set per visual in **Format > General > Properties**
(Size and Position). The values below are the ones used for `assets/powerbi_dashboard.png`.

| # | Visual (Visualizations pane) | Fields | Position x, y / size w x h |
|---|---|---|---|
| 1 | Text box | "Brightleaf Home & Garden: Sales Dashboard (fictional demo data)", 28 pt, bold | 30, 15 / 1480 x 75 |
| 2 | Card (new) | Total Revenue | 30, 105 / 352 x 165 |
| 3 | Card (new) | Gross Margin % | 407, 105 / 352 x 165 |
| 4 | Card (new) | Orders | 784, 105 / 352 x 165 |
| 5 | Card (new) | Average Order Value | 1161, 105 / 352 x 165 |
| 6 | Card (new) | Revenue YoY % (+ visual filter, see below) | 1538, 105 / 352 x 165 |
| 7 | Line chart | X-axis: `dim_date[year_month]`; Y-axis: Total Revenue, Revenue 3M Rolling Avg | 30, 290 / 1230 x 390 |
| 8 | Clustered bar chart | Y-axis: `dim_product[category]`; X-axis: Total Revenue, Gross Profit | 1275, 290 / 615 x 390 |
| 9 | Clustered column chart | X-axis: `dim_customer[region]`; Y-axis: Total Revenue | 30, 695 / 615 x 370 |
| 10 | Donut chart | Legend: `dim_channel[channel]`; Values: Orders | 660, 695 / 570 x 370 |
| 11 | Table | `dim_product[product_name]`, Total Revenue, Gross Margin %, Product Rank by Revenue | 1245, 695 / 645 x 370 |
| 12 | Slicer (style: Dropdown) | `dim_date[year]` | 1530, 10 / 120 x 85 |
| 13 | Slicer (style: Dropdown) | `dim_customer[segment]` | 1655, 10 / 120 x 85 |
| 14 | Slicer (style: Dropdown) | `dim_channel[channel]` | 1780, 10 / 120 x 85 |

Tip: build one card, then copy and paste it (Ctrl+C, Ctrl+V), swap the measure in the Data pane and change only
the position. Same for the slicers. `year` is a number, so its slicer starts as a range slider: set
**Format > Slicer settings > Options > Style: Dropdown**.

For the table (visual 11): **Filters pane > product_name > Filter type: Top N > Show items: Top 10 > By value:
Total Revenue > Apply filter**. Then click the **Total Revenue** column header to sort descending, and turn on
**Format > General > Title** with the text "Top 10 products by revenue".

For the line chart (visual 7): `year_month` is text, so the axis is already categorical (there is no Type
setting to change). By default the months are sorted by revenue, so set **More options (...) > Sort by >
year_month**, then **More options > Sort by > Sort ascending**.

For the YoY card (visual 6): with no year selected, `Revenue YoY %` compares 2024 + 2025 with 2024 alone and
shows about 110%. Give the card a visual-level filter: **Filters pane > Filters on this visual >** drag
`dim_date[year]` in > **Advanced filtering > is > 2025 > Apply filter**. Then in the Build pane open the field's
menu > **Rename for this visual** > `Revenue YoY % (2025 vs 2024)`. The card then shows **10.3%**.

The new card shows large numbers abbreviated (`€ 233.03K`). The exact value is in the table total and in the
DAX check in step 5.

### 7. Check the numbers against the AI analyst
With no slicer selected, these must match the Python app on the same data:

| Check | Python (`data-analyst ... --provider demo`) | Power BI |
|---|---|---|
| Total revenue | `data-analyst "total revenue"` | card *Total Revenue* |
| Revenue by region | `data-analyst "revenue by region"` | column chart (visual 9) |
| Average order value | `data-analyst "average order value"` | card *Average Order Value* |

Expected values: Total Revenue 233,032.85; Orders 880; AOV 264.81; Gross Margin 48.6%; YoY 2025 10.3%;
regions East 57,444.05 / North 48,993.50 / South 71,210.55 / West 55,384.75.

### 8. Save
**File > Save as** > `powerbi/brightleaf_sales_dashboard.pbix`.

### 9. Screenshot for the README
1. Clear all slicers and click an empty spot, so no visual is selected.
2. Press **Win + Shift + S** and select the report canvas, then save the image as `assets/powerbi_dashboard.png`.
   (Alternative: **File > Export > Export to PDF**, then turn the PDF page into a PNG.)


## Notes
- Power BI Desktop is free. Sharing the report online (Power BI Service) needs a work or school account
  and a license; it is not needed for this project.
- No map visual is used on purpose: map visuals send location data to an online service.
