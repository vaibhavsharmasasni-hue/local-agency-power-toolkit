import urllib.request, json, http.cookiejar

cookie_jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookie_jar))

print("=== Step 1: Login ===")
data = json.dumps({'username': 'testuser', 'password': 'testpass'}).encode()
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/auth/login',
    data=data,
    headers={'Content-Type': 'application/json'},
    method='POST'
)
resp = opener.open(req, timeout=5)
result = json.loads(resp.read().decode())
print(f'Login: {resp.status} - user: {result.get("username")}, role: {result.get("role")}')
for c in cookie_jar:
    print(f'  Cookie: {c.name}={c.value[:50]}...')

print()
print('=== Step 2: Campaign Management ===')

# Create campaign
campaign_data = {
    'name': 'Test Campaign 2024',
    'purpose': 'sales_outreach',
    'status': 'ACTIVE',
    'mode': 'SIMULATION_ONLY',
    'calling_preference': 'BUSINESS_HOURS',
    'tenant_id': 'dev-client-00000000-0000-0000-0000-000000000001',
    'created_by': 'testuser'
}
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/campaigns',
    data=json.dumps(campaign_data).encode(),
    headers={'Content-Type': 'application/json'},
    method='POST'
)
resp = opener.open(req, timeout=5)
campaign = json.loads(resp.read().decode())
print(f'Create campaign: {resp.status} - id: {campaign.get("id")}, name: {campaign.get("name")}')
campaign_id = campaign.get('id')

# Get campaign
req = urllib.request.Request(f'http://127.0.0.1:8000/api/v1/campaigns/{campaign_id}', headers={'Content-Type': 'application/json'})
resp = opener.open(req, timeout=5)
campaign_detail = json.loads(resp.read().decode())
print(f'Get campaign: {resp.status} - {campaign_detail.get("name")}, status: {campaign_detail.get("status")}')

# List campaigns
req = urllib.request.Request('http://127.0.0.1:8000/api/v1/campaigns', headers={'Content-Type': 'application/json'})
resp = opener.open(req, timeout=5)
campaigns = json.loads(resp.read().decode())
print(f'List campaigns: {resp.status} - {len(campaigns)} campaigns')