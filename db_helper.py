import sqlite3
import json

def init_db():
    conn = sqlite3.connect('receipts.db')
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            store TEXT NOT NULL,
            items TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def save_receipt(data):
    conn = sqlite3.connect('receipts.db')
    cursor = conn.cursor()
    
    # Python dictionary를 JSON 문자열로 변환하여 저장
    items_json = json.dumps(data.get('items', []))

    cursor.execute(
        "INSERT INTO receipts (date, store, items, amount, category) VALUES (?, ?, ?, ?, ?)",
        (data['date'], data['store'], items_json, data['amount'], data['category'])
    )
    conn.commit()
    conn.close()

def get_summary():
    conn = sqlite3.connect('receipts.db')
    cursor = conn.cursor()
    
    # 기간별/카테고리별 지출 요약 통계
    summary = {}
    
    cursor.execute("SELECT category, SUM(amount) FROM receipts GROUP BY category")
    category_summary = cursor.fetchall()
    summary['category_summary'] = dict(category_summary)
    
    cursor.execute("SELECT strftime('%Y-%W', date), SUM(amount) FROM receipts GROUP BY 1 ORDER BY 1")
    weekly_summary = cursor.fetchall()
    summary['weekly_summary'] = dict(weekly_summary)

    conn.close()
    return summary