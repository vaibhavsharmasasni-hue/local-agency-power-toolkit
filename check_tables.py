import sqlite3
c = sqlite3.connect('D:/vam ai agency/backend/tests/test_data/qa_integration.db')
tables = [r[0] for r in c.execute('SELECT name FROM sqlite_master WHERE type="table"').fetchall()]
for t in sorted(tables):
    print(t)