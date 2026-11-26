import sqlite3
conn = sqlite3.connect(r'C:\Users\User\AppData\Local\Temp\tmp6xq433qo\qa_review.db')
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
print("Tables:", tables)
try:
    cur.execute("SELECT * FROM schema_migrations ORDER BY version")
    for row in cur.fetchall():
        print("Migration:", row)
except Exception as e:
    print("No schema_migrations:", e)
conn.close()
