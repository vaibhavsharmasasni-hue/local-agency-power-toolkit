from sqlalchemy import create_engine, text

engine = create_engine('sqlite:///D:/vam ai agency/backend/tests/test_data/qa_integration.db')
with engine.connect() as conn:
    # List all tables
    result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
    for row in result:
        print(row[0])