import os
#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright

async def inspect_workspace(route, name):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        await page.goto('http://127.0.0.1:5174/#/login', wait_until='networkidle')
        await page.wait_for_selector('input[placeholder="Username"]', timeout=5000)
        await page.fill('input[placeholder="Username"]', 'qa_reviewer')
        await page.fill('input[placeholder="Password"]', 'os.environ.get("QA_REVIEWER_PASSWORD", "")')
        await page.click('button:has-text("Sign In")')
        await page.wait_for_selector('text=Authenticated', timeout=10000)
        
        await page.goto(f'http://127.0.0.1:5174{route}', wait_until='networkidle')
        await asyncio.sleep(2)
        
        main_content = await page.locator('main').inner_html()
        print(f"\n=== {name} ({route}) ===")
        print(main_content[:5000])
        
        await browser.close()

async def main():
    workspaces = [
        ("#/lead-hunter", "Lead Hunter"),
        ("#/crm", "CRM"),
        ("#/campaigns", "Campaigns"),
        ("#/scheduler", "Scheduler"),
        ("#/consent", "Consent"),
        ("#/telephony", "Telephony"),
        ("#/call-history", "Call History"),
        ("#/human-escalation", "Human Escalation"),
    ]
    
    for route, name in workspaces:
        await inspect_workspace(route, name)

asyncio.run(main())