import argparse
import json
import sqlite3
from pathlib import Path
import pandas as pd

def read_csv(path):
    return pd.read_csv(path)

def read_json_lines(path):
    p = Path(path)
    txt = p.read_text()
    try:
        j = json.loads(txt)
        if isinstance(j, list):
            return pd.json_normalize(j)
    except Exception:
        rows = []
        for line in txt.splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return pd.json_normalize(rows)

def main(db_path: str, data_dir: str):
    data_dir = Path(data_dir)
    conn = sqlite3.connect(db_path)

    orders_f = data_dir / 'orders.csv'
    order_items_f = data_dir / 'order_items.csv'
    customers_f = data_dir / 'customers.csv'
    web_events_f = data_dir / 'web_events.json'
    fx_f = data_dir / 'fx_rates.csv'  
    print("Reading inputs...")
    orders = read_csv(orders_f)
    order_items = read_csv(order_items_f)
    customers = read_csv(customers_f)
    web_events = read_json_lines(web_events_f)
    if fx_f.exists():
        fx = read_csv(fx_f) 
    else:
        fx = pd.DataFrame([{'date':'2025-01-01','USD':1.0,'EUR':1.08,'INR':83.2,'GBP':0.79}])

    if 'event_timestamp' in web_events.columns:
        web_events['event_timestamp'] = pd.to_datetime(web_events['event_timestamp'])
    else:

        web_events.rename(columns=lambda c: c.strip(), inplace=True)

    print("Writing tables to SQLite:", db_path)
    orders.to_sql('orders_raw', conn, if_exists='replace', index=False)
    order_items.to_sql('order_items_raw', conn, if_exists='replace', index=False)
    customers.to_sql('customers_raw', conn, if_exists='replace', index=False)
    web_events.to_sql('web_events_raw', conn, if_exists='replace', index=False)
    fx.to_sql('fx_rates_raw', conn, if_exists='replace', index=False)

    print("Ingestion complete.")
    conn.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', default='pipeline.db', help='SQLite DB path')
    parser.add_argument('--data_dir', default='data', help='Directory with input files')
    args = parser.parse_args()
    main(args.db, args.data_dir)