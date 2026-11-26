import sqlite3
conn = sqlite3.connect(r'C:\Users\User\AppData\Local\Temp\tmp6xq433qo\qa_review.db')
cur = conn.cursor()
cur.execute("SELECT username, role FROM reviewer_account")
for row in cur.fetchall():
    print(row)
cur.execute("SELECT company_name, research_status FROM research_candidates")
for row in cur.fetchall():
    print(row)
conn.close()
