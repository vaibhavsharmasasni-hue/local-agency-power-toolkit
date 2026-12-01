import sys
sys.path.insert(0, 'backend')

from app.services.telephony.intelligence import CallScheduler
import asyncio

s = CallScheduler()
print("Scheduler created")

async def test():
    print("Starting test...")
    c = await s.schedule_call('t1', 'c1', 'ct1', '+15551234567', retry_policy='exponential', base_retry_delay_minutes=15, max_retries=3)
    print('Scheduled:', c.schedule_id)
    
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

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)
try:
    loop.run_until_complete(test())
    print("Test passed")
finally:
    loop.close()