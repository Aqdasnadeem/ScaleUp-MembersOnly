"""P2-07 demo data GENERATOR. Writes the demo CSVs only; it does not touch the database.

Two businesses, two sets of files (each business needs its own login, P2-07 acceptance):
    files/   seed 42  -> 'Demo Traders'  (loaded with demo@scaleup.test)
    files2/  seed 7   -> 'Corner Store'  (loaded with demo2@scaleup.test)

Run once from the repo root:   py db/seed.py
The CSVs are then loaded through the real app by backend/scripts/load_demo_data.py.

Planted anomalies for P2-29: sales spike on 15/09/2026, electricity jump in October,
stock-outs at the last weekly snapshot (31/10/2026).
"""
import csv
import datetime as dt
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
START, END = dt.date(2026, 8, 1), dt.date(2026, 10, 31)
SPIKE = dt.date(2026, 9, 15)
STOCKOUT_SKUS = ('GRO-03', 'SNA-02', 'HOU-05')          # zero stock on the last snapshot (31 Oct)

CATS = {'Beverages': ['Green Tea 100g', 'Black Tea 250g', 'Instant Coffee 50g', 'Mango Juice 1L', 'Mineral Water 1.5L', 'Cola 1.5L', 'Energy Drink 250ml', 'Milk 1L'],
        'Snacks': ['Potato Chips', 'Salted Peanuts', 'Chocolate Biscuits', 'Cream Crackers', 'Dates 500g', 'Popcorn', 'Chocolate Bar', 'Dry Fruit Mix'],
        'Grocery': ['Basmati Rice 5kg', 'Wheat Flour 10kg', 'Cooking Oil 3L', 'Sugar 1kg', 'Salt 800g', 'Red Lentils 1kg', 'Chickpeas 1kg', 'Spice Mix'],
        'Household': ['Dish Soap', 'Laundry Powder 1kg', 'Floor Cleaner', 'Tissue Box', 'Garbage Bags', 'Hand Wash', 'Toothpaste', 'Shampoo 400ml'],
        'Stationery': ['Notebook A4', 'Ball Pen Pack', 'Marker Set', 'Glue Stick', 'Stapler', 'Sticky Notes', 'Pencil Box', 'Calculator']}
CUST = ['CUST-%03d' % i for i in range(1, 61)]


def _write(out, name, header, rows):
    path = os.path.join(out, name)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(header)
        cw.writerows(rows)
    return path


def _d(x):
    return x.strftime('%d/%m/%Y')


def build(seed, out):
    """Writes the four CSVs for one business into `out`. Same seed, same files."""
    random.seed(seed)
    os.makedirs(out, exist_ok=True)

    P = []
    for cat, items in CATS.items():
        for i, name in enumerate(items):
            price = random.choice([60, 90, 120, 150, 220, 340, 480, 650, 900, 1450]) * (1 + i % 3 * 0.1)
            P.append(dict(sku='%s-%02d' % (cat[:3].upper(), i + 1), name=name, cat=cat, price=round(price),
                          cost=round(price * random.uniform(0.55, 0.8)), pop=random.choice([1, 1, 2, 3, 5])))

    # sales
    sales, n, day = [], 1, START
    while day <= END:
        k = random.randint(6, 12) + (3 if day.weekday() in (4, 5) else 0)
        for _ in range(k):
            oid = 'INV-%05d' % n
            n += 1
            cust = random.choice(CUST) if random.random() < 0.8 else ''
            for p in random.sample(P, random.randint(1, 3)):
                q = random.choice([1, 1, 2, 3]) * (1 if day != SPIKE else 6)
                sales.append((oid, _d(day), p['sku'], p['name'], p['cat'], q, p['price'], cust, p['cost']))
        day += dt.timedelta(days=1)
    _write(out, 'sales.csv', ['Order No', 'Date', 'SKU', 'Item', 'Category', 'Qty', 'Unit Price', 'Customer', 'Cost Price'], sales)

    # inventory: weekly snapshots, 1 Aug .. 31 Oct = 14 snapshots x 40 products
    inv, day, stock = [], START, {p['sku']: random.randint(40, 120) for p in P}
    while day <= END:
        for p in P:
            stock[p['sku']] = max(0, stock[p['sku']] - random.randint(0, 9 * p['pop'] // 2 + 1))
            if stock[p['sku']] < 8 and random.random() < 0.6:
                stock[p['sku']] += random.randint(60, 120)                      # restock
            s = stock[p['sku']]
            if day + dt.timedelta(days=7) > END and p['sku'] in STOCKOUT_SKUS:  # last snapshot only (31 Oct)
                s = 0
            inv.append((_d(day), p['sku'], p['name'], s))
        day += dt.timedelta(days=7)
    _write(out, 'inventory.csv', ['Date', 'SKU', 'Item', 'Stock'], inv)

    # expenses: 3 months x (5 fixed + 6 supplies) = 33 rows
    exp = []
    for m in (8, 9, 10):
        for cat, amt in (('Rent', 85000), ('Salaries', 160000), ('Electricity', 24000 if m < 10 else 118000),
                         ('Internet', 4500), ('Transport', 18000)):
            exp.append((_d(dt.date(2026, m, 5)), cat, round(amt * random.uniform(0.96, 1.04)), '%s for month %d' % (cat, m)))
        for _ in range(6):
            exp.append((_d(dt.date(2026, m, random.randint(1, 28))), 'Supplies', random.randint(1500, 9000), 'Misc supplies'))
    _write(out, 'expenses.csv', ['Date', 'Category', 'Amount', 'Description'], exp)

    # feedback: 120 reviews
    good = ['Great quality and fast delivery.', 'Fresh stock, will buy again.', 'Price is fair for the quality.',
            'Packaging was perfect.', 'Staff are helpful.']
    bad = ['Package arrived damaged.', 'Too expensive compared to the market.', 'Item was out of stock again.',
           'Delivery took too long.', 'Expired product received.']
    fb = []
    for i in range(1, 121):
        r = random.choices([1, 2, 3, 4, 5], [10, 10, 15, 30, 35])[0]
        fb.append(('R-%04d' % i, _d(START + dt.timedelta(days=random.randint(0, 90))), random.choice(P)['name'], r,
                   random.choice(bad if r <= 2 else good)))
    _write(out, 'feedback.csv', ['Review ID', 'Date', 'Product', 'Rating', 'Review'], fb)


if __name__ == '__main__':
    base = os.path.join(HERE, 'seed_files')
    build(42, os.path.join(base, 'files'))     # Demo Traders
    build(7, os.path.join(base, 'files2'))     # Corner Store
    print('wrote', base)
