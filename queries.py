import sqlite3
import pandas as pd
from datetime import date, timedelta

DB = 'pipeline.db'

def daily_gmv(db=DB, days=30):
    conn = sqlite3.connect(db)
    q = f"""
    SELECT order_date AS date, SUM(total_amount_usd) AS gmv_usd
    FROM orders_fact
    WHERE order_date >= date('{(date.today()-timedelta(days=days)).isoformat()}')
    GROUP BY order_date
    ORDER BY order_date DESC
    LIMIT 30;
    """
    df = pd.read_sql_query(q, conn)
    conn.close()
    return df

def top_countries(db=DB, days=30, top_n=5):
    conn = sqlite3.connect(db)
    q = f"""
    SELECT c.country, SUM(o.total_amount_usd) AS gmv_usd
    FROM orders_fact o
    JOIN customers_dim c ON o.customer_id = c.customer_id
    WHERE o.order_date >= date('{(date.today()-timedelta(days=days)).isoformat()}')
    GROUP BY c.country
    ORDER BY gmv_usd DESC
    LIMIT {top_n};
    """
    df = pd.read_sql_query(q, conn)
    conn.close()
    return df

def repeat_customer_gmv_pct(db=DB, days=30):
    conn = sqlite3.connect(db)
    q_total = f"""
    SELECT SUM(total_amount_usd) AS total_gmv
    FROM orders_fact
    WHERE order_date >= date('{(date.today()-timedelta(days=days)).isoformat()}');
    """
    total = pd.read_sql_query(q_total, conn)['total_gmv'].iloc[0] or 0.0

    q_repeat = f"""
    SELECT SUM(o.total_amount_usd) AS repeat_gmv
    FROM orders_fact o
    JOIN customers_dim c ON o.customer_id = c.customer_id
    WHERE o.order_date >= date('{(date.today()-timedelta(days=days)).isoformat()}')
      AND c.is_repeat_customer = 1;
    """
    repeat = pd.read_sql_query(q_repeat, conn)['repeat_gmv'].iloc[0] or 0.0
    conn.close()
    pct = (repeat / total * 100.0) if total > 0 else 0.0
    return {'total_gmv': float(total), 'repeat_gmv': float(repeat), 'pct_repeat': pct}

if __name__ == '__main__':
    print("Daily GMV (last 30 days):")
    print(daily_gmv().head())
    print("\nTop countries by GMV (last 30 days):")
    print(top_countries().head())
    print("\nRepeat customer GMV % (last 30 days):")
    print(repeat_customer_gmv_pct())
