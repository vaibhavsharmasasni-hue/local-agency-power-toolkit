import sqlite3

# Check the database for users
conn = sqlite3.connect('backend.db')
cursor = conn.cursor()

# Check tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Check reviewer_account table
cursor.execute('SELECT * FROM reviewer_account')
reviewers = cursor.fetchall()
print('Reviewers:', reviewers)

conn.close()