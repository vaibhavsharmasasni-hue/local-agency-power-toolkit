import tempfile, os
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session
from app.migrations.manager import run_migrations
from app.models.call_history import CallRecord, CallDirection, CallOutcome
from app.models.client_company import ClientCompany
from datetime import datetime, timezone

tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
tmp.close()
db_path = tmp.name

try:
    engine = create_engine(f'sqlite:///{db_path}')
    run_migrations(engine)
    
    inspector = inspect(engine)
    tables = sorted(inspector.get_table_names())
    print(f'Total tables: {len(tables)}')
    
    key_tables = ['campaigns', 'consent_records', 'scheduled_call_jobs', 'call_records', 'scheduler_state', 'webhook_endpoints', 'followup_templates', 'audit_logs']
    all_exist = True
    for t in key_tables:
        exists = t in tables
        if not exists:
            all_exist = False
        print(f'  {t}: {"EXISTS" if exists else "MISSING"}')
    
    assert all_exist, 'Some key tables missing!'
    
    session = Session(engine)
    
    # Insert tenant first (FK dependency)
    tenant = ClientCompany(id='tenant-1', name='Test Tenant', is_active=True)
    session.add(tenant)
    session.commit()
    
    record = CallRecord(
        id='test-call-1',
        tenant_id='tenant-1',
        direction=CallDirection.OUTBOUND,
        call_id='call-123',
        outcome=CallOutcome.COMPLETED,
        duration_seconds=180,
        dnc_checked=True,
        consent_verified=True,
        business_hours_verified=True,
        created_by='user-1',
        created_at=datetime.now(timezone.utc),
    )
    session.add(record)
    session.commit()
    
    # Reconnect with new session
    session2 = Session(engine)
    fetched = session2.get(CallRecord, 'test-call-1')
    assert fetched is not None, 'call_records persistence failed!'
    assert fetched.call_id == 'call-123'
    assert fetched.outcome == CallOutcome.COMPLETED
    assert fetched.duration_seconds == 180
    print('  call_records persistence + reconnect: PASS')
    
    session.close()
    session2.close()
    engine.dispose()
finally:
    if os.path.exists(db_path):
        os.remove(db_path)

print()
print('ALL VERIFICATIONS PASSED')
