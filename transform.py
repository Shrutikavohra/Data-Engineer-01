import argparse
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime

def load_df(conn, table):
    return pd.read_sql_query(f"SELECT * FROM {table}", conn)

def normalize_fx(fx_df):
    if {'date'}.issubset(fx_df.columns) and any(c for c in fx_df.columns if c.upper()!='DATE'):
        long = fx_df.melt(id_vars=['date'], var_name='currency', value_name='rate')
        long['date'] = pd.to_datetime(long['date']).dt.date
        return long
    elif set(['date','currency','rate']).issubset(fx_df.columns):
        fx_df['date'] = pd.to_datetime(fx_df['date']).dt.date
        return fx_df[['date','currency','rate']]
    else:
        return pd.DataFrame([{'date': datetime.today().date(), 'currency':'USD', 'rate':1.0}])

def convert_amounts_to_usd(order_amount, currency, fx_long, order_date):
    key = (order_date, currency)
    row = fx_long[(fx_long['date']==order_date) & (fx_long['currency']==currency)]
    if not row.empty:
        return order_amount / float(row['rate'].iloc[0])
    prior = fx_long[(fx_long['currency']==currency) & (fx_long['date'] < order_date)]
    if not prior.empty:
        rate = prior.sort_values('date', ascending=False).iloc[0]['rate']
        return order_amount / float(rate)
    if currency.upper() == 'USD':
        return order_amount
    return np.nan

def main(db_path):
    conn = sqlite3.connect(db_path)
    orders = load_df(conn, 'orders_raw')
    items = load_df(conn, 'order_items_raw')
    customers = load_df(conn, 'customers_raw')
    fx_raw = load_df(conn, 'fx_rates_raw')

    orders['order_timestamp'] = pd.to_datetime(orders['order_timestamp'])
    orders['order_date'] = orders['order_timestamp'].dt.date
    customers['signup_date'] = pd.to_datetime(customers['signup_date']).dt.date

    fx_long = normalize_fx(fx_raw) 

    items['quantity'] = items['quantity'].fillna(0).astype(int)
    items['line_total'] = items['quantity'] * items['unit_price']
    order_line_totals = items.groupby('order_id', as_index=False)['line_total'].sum().rename(columns={'line_total':'items_total'})

    orders = orders.merge(order_line_totals, on='order_id', how='left')
    orders['items_total'] = orders['items_total'].fillna(0.0)

    orders['order_amount_used'] = orders['items_total']
    orders.loc[orders['order_amount_used']==0, 'order_amount_used'] = orders.loc[orders['order_amount_used']==0, 'order_amount']

    orders['order_date_dt'] = pd.to_datetime(orders['order_date']).dt.date
    orders['total_amount_usd'] = orders.apply(lambda r: convert_amounts_to_usd(
        float(r['order_amount_used']) if pd.notnull(r['order_amount_used']) else 0.0,
        r['currency'] if pd.notnull(r['currency']) else 'USD',
        fx_long,
        r['order_date_dt']
    ), axis=1)

    orders['total_amount_usd'] = orders['total_amount_usd'].fillna(0.0)

    orders['order_date'] = pd.to_datetime(orders['order_timestamp']).dt.date
    orders['order_hour'] = pd.to_datetime(orders['order_timestamp']).dt.hour

    first_orders = orders.groupby('customer_id', as_index=False)['order_date'].min().rename(columns={'order_date':'first_order_date'})
    order_counts = orders.groupby('customer_id', as_index=False)['order_id'].nunique().rename(columns={'order_id':'order_count'})

    customers_dim = customers.merge(first_orders, on='customer_id', how='left').merge(order_counts, on='customer_id', how='left')
    customers_dim['order_count'] = customers_dim['order_count'].fillna(0).astype(int)
    customers_dim['is_repeat_customer'] = customers_dim['order_count'] >= 2
    customers_dim.rename(columns={'signup_date':'signup_date'}, inplace=True)

    orders_fact = orders[['order_id','customer_id','order_timestamp','order_date','order_hour','currency','order_amount_used','items_total','total_amount_usd']].copy()
    orders_fact.rename(columns={'order_amount_used':'order_amount_original'}, inplace=True)

    customers_dim.to_sql('customers_dim', conn, if_exists='replace', index=False)
    orders_fact.to_sql('orders_fact', conn, if_exists='replace', index=False)

    try:
        we = load_df(conn, 'web_events_raw')
        if not we.empty:
            we['event_timestamp'] = pd.to_datetime(we['event_timestamp'], errors='coerce')
            we.to_sql('web_events_fact', conn, if_exists='replace', index=False)
    except Exception:
        pass

    print("Transformations complete. Tables created: customers_dim, orders_fact")
    conn.close()

if __name__ == '__main__':
    import sys
    db = 'pipeline.db' if len(sys.argv) < 2 else sys.argv[1]
    main(db)
