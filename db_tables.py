import sqlite3
c = sqlite3.connect('D:/vam ai agency/backend/tests/test_data/qa_integration.db')
t = c.execute('SELECT name FROM sqlite_master WHERE type="table"')
print([r[0] for r in t.fetchall()])