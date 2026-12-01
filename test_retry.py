import sys
sys.path.insert(0, 'backend')
import asyncio
from app.services.telephony.intelligence import CallScheduler

print("Creating scheduler...")
s = CallScheduler()
print("Scheduler created")

async def test():
    print("Scheduling call...")
    c = await s.schedule_call('t1', 'c1', 'ct1', '+15551234567', retry_policy='exponential', base_retry_delay_minutes=15, max_retries=3)
    print('ok:', c.schedule_id)
    print("Recording first attempt...")
    await s.record_attempt(c.schedule_id, 'unreachable')
    print('First attempt recorded')
    print("Getting next execution time...")
    next_time = await s.get_next_execution_time(c.schedule_id)
    print('Next time:', next_time)
    print("Recording second attempt...")
    await s.record_attempt(c.schedule_id, 'unreachable')
    print('Second attempt recorded')
    print("Getting next execution time 2...")
    next_time2 = await s.get_next_execution_time(c.schedule_id)
    print('Next time 2:', next_time2)

print("Running test...")
asyncio.run(test())
print("Test completed")