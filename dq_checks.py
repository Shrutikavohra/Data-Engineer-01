import sqlite3
import pandas as pd

def run_checks(db_path='pipeline.db'):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    checks = []

    q1 = """
    SELECT order_id, COUNT(*) AS cnt FROM orders_fact GROUP BY order_id HAVING cnt > 1;
    """
    dup = pd.read_sql_query(q1, conn)
    checks.append(('No duplicate order_id', dup.empty, dup))

    q2 = """
    SELECT o.order_id, o.order_amount_original AS order_amt, IFNULL(sum(i.quantity * i.unit_price),0) AS items_sum
    FROM orders_fact o
    LEFT JOIN order_items_raw i ON o.order_id = i.order_id
    GROUP BY o.order_id;
    """
    df2 = pd.read_sql_query(q2, conn)
    df2['diff_pct'] = ((df2['order_amt'] - df2['items_sum']).abs()) / (df2['items_sum'].replace(0,1))
    failed2 = df2[df2['diff_pct'] > 0.05]
    checks.append(('order_amount ~ sum(order_items) within 5%', failed2.empty, failed2))

    q3 = """
    SELECT o.order_id FROM orders_fact o
    LEFT JOIN customers_dim c ON o.customer_id = c.customer_id
    WHERE c.customer_id IS NULL;
    """
    bad_customers = pd.read_sql_query(q3, conn)
    checks.append(('Orders mapped to valid customer_id', bad_customers.empty, bad_customers))

    q4 = "SELECT COUNT(*) AS cnt_null_ts FROM orders_fact WHERE order_timestamp IS NULL;"
    cnt_null_ts = pd.read_sql_query(q4, conn)
    checks.append(('order_timestamp not null', int(cnt_null_ts['cnt_null_ts'].iloc[0]) == 0, cnt_null_ts))

    q5 = "SELECT order_id, total_amount_usd FROM orders_fact WHERE total_amount_usd < 0;"
    neg_orders = pd.read_sql_query(q5, conn)
    q5b = "SELECT * FROM order_items_raw WHERE quantity < 0 OR unit_price < 0;"
    neg_items = pd.read_sql_query(q5b, conn)
    checks.append(('No negative amounts or quantities (orders)', neg_orders.empty, neg_orders))
    checks.append(('No negative amounts or quantities (items)', neg_items.empty, neg_items))

    all_pass = True
    for name, passed, details in checks:
        print(f"CHECK: {name} -- {'PASS' if passed else 'FAIL'}")
        if not passed:
            all_pass = False
            print(details.head().to_string(index=False))
            print("----")
    if all_pass:
        print("ALL DATA QUALITY CHECKS PASSED ✅")
    else:
        print("SOME CHECKS FAILED ❌ - please inspect printed output.")
    conn.close()

if __name__ == '__main__':
    run_checks()