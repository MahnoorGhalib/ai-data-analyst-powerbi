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
1. Select the `fact_sales` table in the Data pane.
2. **Modeling > New measure**, paste one measure from `powerbi/measures.dax` (from its name to the end of
   its formula), press Enter. Repeat for all 17 measures.
3. Formatting (select the measure, then **Measure tools**):

| Measure | Format |
|---|---|
| Total Revenue, Total Cost, Gross Profit, Average Order Value, Revenue LY, Revenue YTD, Revenue 3M Rolling Avg | Currency (€), 2 decimals |
| Gross Margin %, Revenue YoY %, Average Discount %, Repeat Customer Rate %, Revenue Share % | Percentage, 1 decimal |
| Orders, Units Sold, Customers, Repeat Customers, Product Rank by Revenue | Whole number |

### 6. Build the dashboard page
Rename the page to **Sales overview** (double-click the tab). Canvas: 16:9 (default).

| # | Visual (Visualizations pane) | Fields | Position |
|---|---|---|---|
| 1 | Text box | "Brightleaf Home & Garden: Sales Dashboard (fictional demo data)" | top, full width |
| 2 | Card (new) | Total Revenue | row 1, 1st |
| 3 | Card (new) | Gross Margin % | row 1, 2nd |
| 4 | Card (new) | Orders | row 1, 3rd |
| 5 | Card (new) | Average Order Value | row 1, 4th |
| 6 | Card (new) | Revenue YoY % | row 1, 5th |
| 7 | Line chart | X-axis: `dim_date[year_month]`; Y-axis: Total Revenue, Revenue 3M Rolling Avg | row 2, left (2/3 width) |
| 8 | Clustered bar chart | Y-axis: `dim_product[category]`; X-axis: Total Revenue, Gross Profit | row 2, right |
| 9 | Clustered column chart | X-axis: `dim_customer[region]`; Y-axis: Total Revenue | row 3, left |
| 10 | Donut chart | Legend: `dim_channel[channel]`; Values: Orders | row 3, middle |
| 11 | Table | `dim_product[product_name]`, Total Revenue, Gross Margin %, Product Rank by Revenue | row 3, right |
| 12 | Slicer (dropdown) | `dim_date[year]` | top right |
| 13 | Slicer (dropdown) | `dim_customer[segment]` | top right |
| 14 | Slicer (dropdown) | `dim_channel[channel]` | top right |

For the table (visual 11): **Filters pane > product_name > Filter type: Top N > Show items: Top 10 > By value:
Total Revenue > Apply filter**. Then sort the table by Total Revenue, descending.

For the line chart (visual 7): **Format > X-axis > Type: Categorical**, so every month shows as a label.

### 7. Check the numbers against the AI analyst
With no slicer selected, these must match the Python app on the same data:

| Check | Python (`data-analyst ... --provider demo`) | Power BI |
|---|---|---|
| Total revenue | `data-analyst "total revenue"` | card *Total Revenue* |
| Revenue by region | `data-analyst "revenue by region"` | column chart (visual 9) |
| Average order value | `data-analyst "average order value"` | card *Average Order Value* |

### 8. Save
**File > Save as** > `powerbi/brightleaf_sales_dashboard.pbix`.

### 9. Screenshot for the README
1. Clear all slicers. Press **Win + Shift + S** and select the report canvas.
2. Save the image as `assets/powerbi_dashboard.png`.


## Notes
- Power BI Desktop is free. Sharing the report online (Power BI Service) needs a work or school account
  and a license; it is not needed for this project.
- No map visual is used on purpose: map visuals send location data to an online service.
