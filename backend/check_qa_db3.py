import sqlite3
conn = sqlite3.connect(r'C:\Users\User\AppData\Local\Temp\tmp6xq433qo\qa_review.db')
cur = conn.cursor()
cur.execute("SELECT username, role, password_hash FROM reviewer_accounts")
for row in cur.fetchall():
    print(f"Username: {row[0]}, Role: {row[1]}, Hash starts with: {row[2][:30]}...")
cur.execute("SELECT company_name, research_status FROM research_candidates")
for row in cur.fetchall():
    print(f"Candidate: {row[0]}, Status: {row[1]}")
conn.close()
