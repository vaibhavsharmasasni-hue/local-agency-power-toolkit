import http.client, json

# Login
conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=5)
data = json.dumps({"username": "testuser", "password": "testpass"})
conn.request("POST", "/api/v1/auth/login", body=data, headers={"Content-Type": "application/json"})
resp = conn.getresponse()
result = json.loads(resp.read().decode())
print(f"Login status: {resp.status}")
print(f"Login result: {result}")

# Get cookies from response
cookies = resp.getheaders()
session_cookie = None
csrf_cookie = None
for name, value in cookies:
    if name.lower() == "set-cookie":
        if value.startswith("reviewer_session="):
            session_cookie = value.split(";")[0]
        if value.startswith("reviewer_csrf="):
            csrf_cookie = value.split(";")[0]
print(f"Session cookie: {session_cookie[:40] if session_cookie else None}...")
print(f"CSRF cookie: {csrf_cookie[:40] if csrf_cookie else None}...")

# Try with Authorization header (Bearer token)
print()
print("=== Test with Authorization header (Bearer token) ===")
conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=5)
req_headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {session_cookie}"
}
conn.request("GET", "/api/v1/campaigns", headers=req_headers)
resp = conn.getresponse()
print(f"GET /api/v1/campaigns with Authorization header: {resp.status}")
resp_body = resp.read().decode()
print(f"Response: {resp_body[:200]}")

# Try with Cookie header only
print()
print("=== Try with Cookie header only ===")
conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=5)
req_headers = {
    "Content-Type": "application/json",
    "Cookie": f"reviewer_session={session_cookie}"
}
conn.request("GET", "/api/v1/campaigns", headers=req_headers)
resp = conn.getresponse()
resp_body = resp.read().decode()
print(f"GET /api/v1/campaigns with Cookie header: {resp.status}")
print(f"Response: {resp_body[:200]}")