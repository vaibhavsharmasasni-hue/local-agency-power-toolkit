import sys
sys.path.insert(0, 'backend')

# Test without asyncio
from app.services.telephony.intelligence import CallScheduler

s = CallScheduler()
print("Scheduler created")

# Test synchronous parts
import asyncio

async def test():
    print("Starting test...")
    c = await s.schedule_call('t1', 'c1', 'ct1', '+15551234567', retry_policy='exponential', base_retry_delay_minutes=15, max_retries=3)
    print('Scheduled:', c.schedule_id)
    print("Call object:", c)

# Run with explicit event loop
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)
try:
    loop.run_until_complete(test())
    print("Test passed")
finally:
    loop.close()