"""Generate the FICTIONAL demo data for "Brightleaf Home & Garden", an online shop that does not exist.

Writes:
  demo_data/sales.csv          one flat table (one row per order line), for the AI analyst
  powerbi/data/fact_sales.csv  the same data as a star schema, for Power BI
  powerbi/data/dim_*.csv

Run from the repo root:  python scripts/make_demo_data.py
The random seed is fixed, so the files are the same every time.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rng = random.Random(42)

PRODUCTS = [  # (name, category, price)
    ("Rattan Floor Lamp", "Lighting", 89.0), ("Brass Desk Lamp", "Lighting", 54.0),
    ("LED Fairy Lights 10m", "Lighting", 19.5), ("Paper Pendant Shade", "Lighting", 34.0),
    ("Linen Cushion Cover", "Textiles", 24.0), ("Wool Throw Blanket", "Textiles", 69.0),
    ("Cotton Bath Towel Set", "Textiles", 39.0), ("Jute Area Rug 160x230", "Textiles", 129.0),
    ("Stoneware Dinner Set", "Kitchen", 79.0), ("Enamel Cooking Pot", "Kitchen", 64.0),
    ("Bamboo Chopping Board", "Kitchen", 22.0), ("Glass Storage Jars (3)", "Kitchen", 18.0),
    ("Ceramic Plant Pot", "Garden", 27.0), ("Hanging Herb Planter", "Garden", 32.0),
    ("Solar Garden Lantern", "Garden", 29.0), ("Teak Garden Bench", "Garden", 249.0),
    ("Oak Wall Shelf", "Decor", 45.0), ("Round Wall Mirror", "Decor", 95.0),
    ("Scented Soy Candle", "Decor", 16.0), ("Woven Storage Basket", "Decor", 29.0),
    ("Framed Botanical Print", "Decor", 38.0), ("Dried Flower Bouquet", "Decor", 26.0),
]
FIRST = ["Lena", "Jonas", "Mia", "Felix", "Sara", "Paul", "Nora", "Elias", "Amira", "Luca", "Hanna", "Theo",
         "Clara", "Omar", "Ida", "Max", "Leyla", "Ben", "Emma", "Noah", "Zoe", "Finn", "Lia", "Karim"]
LAST = ["Becker", "Hoffmann", "Schulz", "Keller", "Wagner", "Brandt", "Richter", "Vogel", "Lorenz", "Frank",
        "Kraus", "Berger", "Arslan", "Novak", "Peters", "Lang", "Sommer", "Winter", "Hahn", "Roth"]
CITIES = {"North": ["Hamburg", "Bremen", "Kiel"], "South": ["Munich", "Nuremberg", "Stuttgart"],
          "East": ["Berlin", "Leipzig", "Dresden"], "West": ["Cologne", "Dusseldorf", "Frankfurt"]}
REGION_WEIGHTS = {"North": 0.22, "South": 0.33, "East": 0.20, "West": 0.25}
CHANNELS = {"Website": 0.55, "Mobile app": 0.30, "Marketplace": 0.15}
MONTH_WEIGHT = [0.8, 0.75, 0.9, 1.0, 1.1, 1.05, 0.95, 0.9, 1.0, 1.1, 1.4, 1.6]  # spring garden + Q4 peak
START, END = date(2024, 1, 1), date(2025, 12, 31)


def pick(weights: dict[str, float]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def build():
    products = []
    for i, (name, cat, price) in enumerate(PRODUCTS, start=1):
        products.append({"product_key": i, "product_id": f"P{i:03d}", "product_name": name, "category": cat,
                         "list_price": price, "unit_cost": round(price * rng.uniform(0.42, 0.6), 2)})
    customers = []
    names = rng.sample([f"{f} {la}" for f in FIRST for la in LAST], 180)  # unique fictional names
    for i, name in enumerate(names, start=1):
        region = pick(REGION_WEIGHTS)
        customers.append({"customer_key": i, "customer_id": f"C{i:04d}", "customer_name": name,
                          "segment": "Business" if rng.random() < 0.18 else "Consumer",
                          "region": region, "city": rng.choice(CITIES[region])})
    popular = [3 if p["category"] in ("Decor", "Lighting") else 2 for p in products]
    loyal = [5 if rng.random() < 0.15 else 1 for _ in customers]  # some customers order often

    days = [START + timedelta(d) for d in range((END - START).days + 1)]
    day_w = [MONTH_WEIGHT[d.month - 1] * (1.18 if d.year == 2025 else 1.0) * (1.15 if d.weekday() >= 5 else 1.0)
             for d in days]
    rows = []
    for n in range(1, 881):
        day = rng.choices(days, weights=day_w)[0]
        cust = rng.choices(customers, weights=loyal)[0]
        channel = pick(CHANNELS)
        lines = rng.choices([1, 2, 3, 4], weights=[0.35, 0.3, 0.22, 0.13])[0]
        chosen = set()
        for line in range(1, lines + 1):
            prod = rng.choices(products, weights=popular)[0]
            if prod["product_key"] in chosen:
                continue
            chosen.add(prod["product_key"])
            qty = rng.choices([1, 2, 3, 4], weights=[0.6, 0.25, 0.1, 0.05])[0]
            if cust["segment"] == "Business":
                qty += rng.choice([2, 4, 6])
            discount = rng.choices([0.0, 0.1, 0.2], weights=[0.75, 0.2, 0.05])[0]
            revenue = round(prod["list_price"] * qty * (1 - discount), 2)
            cost = round(prod["unit_cost"] * qty, 2)
            rows.append({"order_id": f"O{n:05d}", "line_number": line, "order_date": day, "customer": cust,
                         "product": prod, "channel": channel, "quantity": qty, "discount": discount,
                         "revenue": revenue, "cost": cost})
    rows.sort(key=lambda r: (r["order_date"], r["order_id"], r["line_number"]))
    return products, customers, days, rows


def write(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main() -> None:
    products, customers, days, rows = build()
    flat = [{"order_id": r["order_id"], "order_date": r["order_date"].isoformat(),
             "customer_id": r["customer"]["customer_id"], "customer_name": r["customer"]["customer_name"],
             "customer_segment": r["customer"]["segment"], "region": r["customer"]["region"],
             "city": r["customer"]["city"], "channel": r["channel"], "product_id": r["product"]["product_id"],
             "product_name": r["product"]["product_name"], "category": r["product"]["category"],
             "unit_price": r["product"]["list_price"], "quantity": r["quantity"], "discount": r["discount"],
             "revenue": r["revenue"], "cost": r["cost"], "profit": round(r["revenue"] - r["cost"], 2)}
            for r in rows]
    write(ROOT / "demo_data" / "sales.csv", flat)

    channels = [{"channel_key": i, "channel": c} for i, c in enumerate(CHANNELS, start=1)]
    channel_key = {c["channel"]: c["channel_key"] for c in channels}
    data = ROOT / "powerbi" / "data"
    write(data / "dim_product.csv", products)
    write(data / "dim_customer.csv", customers)
    write(data / "dim_channel.csv", channels)
    write(data / "dim_date.csv", [{"date_key": int(d.strftime("%Y%m%d")), "date": d.isoformat(), "year": d.year,
                                   "quarter": f"Q{(d.month - 1) // 3 + 1}", "month_number": d.month,
                                   "month_name": d.strftime("%B"), "year_month": d.strftime("%Y-%m"),
                                   "weekday": d.strftime("%A"), "is_weekend": d.weekday() >= 5} for d in days])
    write(data / "fact_sales.csv", [{"order_id": r["order_id"], "line_number": r["line_number"],
                                     "date_key": int(r["order_date"].strftime("%Y%m%d")),
                                     "customer_key": r["customer"]["customer_key"],
                                     "product_key": r["product"]["product_key"],
                                     "channel_key": channel_key[r["channel"]], "quantity": r["quantity"],
                                     "unit_price": r["product"]["list_price"], "discount": r["discount"],
                                     "revenue": r["revenue"], "cost": r["cost"]} for r in rows])
    print(f"Wrote {len(flat)} order lines ({len({r['order_id'] for r in rows})} orders), "
          f"{len(products)} products, {len(customers)} customers.")


if __name__ == "__main__":
    main()
