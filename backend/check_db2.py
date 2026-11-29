import sqlite3

# Check the actual database
conn = sqlite3.connect('/sessions/friendly-practical-cannon/mnt/vam ai agency/crm_dev.db')
cursor = conn.cursor()

# Check tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Check reviewer_account table
try:
    cursor.execute('SELECT * FROM reviewer_account')
    reviewers = cursor.fetchall()
    print('Reviewers:', reviewers)
except Exception as e:
    print('Reviewer table error:', e)

conn.close()