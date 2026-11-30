import tempfile, os, asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import event, text
from app.models.base import Base
from app.models.refresh_token import RefreshToken

with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
    temp_db_path = tmp.name

async_database_url = f'sqlite+aiosqlite:///{temp_db_path}'
async_engine = create_async_engine(async_database_url, echo=False, connect_args={'check_same_thread': False})

@event.listens_for(async_engine.sync_engine, 'connect')
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON')
    cursor.close()

async def test():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_engine.connect() as conn:
        query = "SELECT name FROM sqlite_master WHERE type='table' AND name='refresh_tokens'"
        result = await conn.execute(text(query))
        rows = result.fetchall()
        print(f'Table exists: {len(rows) > 0}')
        if rows:
            print(f'Table name: {rows[0][0]}')

    await async_engine.dispose()
    os.remove(temp_db_path)

asyncio.run(test())
