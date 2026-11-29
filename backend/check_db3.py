import sqlite3

# Check the actual database
conn = sqlite3.connect('D:/vam ai agency/backend/tests/test_data/qa_browser_integration.db')
cursor = conn.cursor()

# Check tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Check reviewer_accounts table
try:
    cursor.execute('SELECT * FROM reviewer_accounts')
    reviewers = cursor.fetchall()
    print('Reviewers:', reviewers)
except Exception as e:
    print('Reviewer table error:', e)

conn.close()