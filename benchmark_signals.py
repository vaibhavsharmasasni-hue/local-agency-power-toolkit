import urllib.request
import json
import time

BASE = "http://127.0.0.1:8000/api/v1"

def benchmark_signals(job_id, label):
    url = BASE + "/research-jobs/" + job_id + "/signals?limit=200&offset=0"
    start = time.time()
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req) as resp:
        body = resp.read()
        elapsed_ms = (time.time() - start) * 1000
        data = json.loads(body)
    
    payload_size = len(body)
    candidate_count = data.get("candidate_count")
    event_count = data.get("event_count")
    events = data.get("events", [])
    
    print("=== " + label + " ===")
    print("Job ID: " + job_id)
    print("API latency: %.1f ms" % elapsed_ms)
    print("Payload size: %d bytes" % payload_size)
    print("Candidate count: %d" % candidate_count)
    print("Event count: %d" % event_count)
    print("Request count: 1 (single batch endpoint - no per-candidate loop)")
    print("Events returned: %d" % len(events))
    if events:
        print("Sample event keys: " + ", ".join(sorted(events[0].keys())))
        print("Sample event: " + json.dumps(events[0], indent=2)[:500])
    print()

# Test pagination on 50-candidate job
url = BASE + "/research-jobs/86b40137-ab11-47a8-97e3-026af87a82cb/signals?limit=10&offset=0"
start = time.time()
req = urllib.request.Request(url)
with urllib.request.urlopen(req) as resp:
    body = resp.read()
    elapsed_ms = (time.time() - start) * 1000
    data = json.loads(body)
print("=== Pagination test (limit=10, offset=0) ===")
print("API latency: %.1f ms" % elapsed_ms)
print("Payload size: %d bytes" % len(body))
print("Candidate count: %d" % data.get("candidate_count"))
print("Event count: %d" % data.get("event_count"))
print("Events on this page: %d" % len(data.get("events", [])))
print("Limit: %d, Offset: %d" % (data.get("limit"), data.get("offset")))
print()

# Test offset=10
url = BASE + "/research-jobs/86b40137-ab11-47a8-97e3-026af87a82cb/signals?limit=10&offset=10"
start = time.time()
req = urllib.request.Request(url)
with urllib.request.urlopen(req) as resp:
    body = resp.read()
    elapsed_ms = (time.time() - start) * 1000
    data = json.loads(body)
print("=== Pagination test (limit=10, offset=10) ===")
print("API latency: %.1f ms" % elapsed_ms)
print("Events on this page: %d" % len(data.get("events", [])))
print("Limit: %d, Offset: %d" % (data.get("limit"), data.get("offset")))

benchmark_signals("a7641314-402b-4a2a-972e-a09292cc824b", "10-candidate cohort")
benchmark_signals("86b40137-ab11-47a8-97e3-026af87a82cb", "50-candidate cohort")
