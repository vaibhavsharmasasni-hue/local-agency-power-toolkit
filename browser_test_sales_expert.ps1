#!/usr/bin/env pwsh
# browser_test_sales_expert.ps1
# Phase 2 Step 2 — Real Browser Acceptance Test Runner
# Executes the Sales Expert 9-module journey through real browser controls.
# Uses Playwright (free, open-source) — no paid dependencies.

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$frontendDir = Join-Path $scriptDir "frontend"
$backendDir = Join-Path $scriptDir "backend"
$qaDbPath = Join-Path $backendDir "tests\test_data\qa_browser_integration.db"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Browser Test: Sales Expert Acceptance" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Frontend: $frontendDir"
Write-Host "Backend: $backendDir"
Write-Host "QA DB: $qaDbPath"
Write-Host ""

# ---------------------------------------------------------------------------
# Step 1: Setup isolated QA database for the backend
# ---------------------------------------------------------------------------
Write-Host "[1/6] Setting up isolated QA database..." -ForegroundColor Yellow

# Remove existing QA database if present
if (Test-Path $qaDbPath) {
    Remove-Item $qaDbPath -Force
}

# Set environment variables for the backend
# Convert path to forward slashes for SQLite URL compatibility
$qaDbUrlPath = $qaDbPath.Replace('\', '/')
$env:DATABASE_URL = "sqlite:///$qaDbUrlPath"
$env:DEV_MODE = "true"
$env:DEV_TENANT_ID = "dev-client-00000000-0000-0000-0000-000000000001"
$env:REVIEWER_AUTH_ENABLED = "true"
$env:REVIEWER_SESSION_SECRET = "qa-browser-test-secret-do-not-use-in-production"
$env:BOOTSTRAP_ENABLED = "false"

# Seed the database using a Python script
$seedScript = @"
import sys, os, uuid
sys.path.insert(0, r'$backendDir')
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

QA_DB_PATH = r'$qaDbUrlPath'
engine = create_engine(f"sqlite:///{QA_DB_PATH}", connect_args={"check_same_thread": False})

@event.listens_for(engine, "connect")
def _fk(dbapi_conn, conn_rec):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()

from app.migrations.manager import run_migrations
run_migrations(engine)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
db = SessionLocal()
try:
    from app.crud import client_company, reviewer_account, negotiation_policy
    from app.crud.client_product_service import client_product_service_catalog as cps_crud
    from app.schemas import ClientCompanyCreate, NegotiationPolicyCreate
    from app.services.auth_security import hash_password

    TENANT_ID = "dev-client-00000000-0000-0000-0000-000000000001"
    REVIEWER_USERNAME = "qa_reviewer"
    REVIEWER_PASSWORD = "QaReviewerPass123!"

    # Seed tenant
    if client_company.get(db, id=TENANT_ID) is None:
        obj = client_company.create(db, obj_in=ClientCompanyCreate(name="QA Browser Tenant", industry="technology", status="active"))
        obj.id = TENANT_ID
        db.add(obj)
        db.commit()

    # Seed reviewer
    if reviewer_account.get_by_username(db, client_company_id=TENANT_ID, username=REVIEWER_USERNAME) is None:
        reviewer_account.create_account(db, client_company_id=TENANT_ID, username=REVIEWER_USERNAME, password_hash=hash_password(REVIEWER_PASSWORD), role="reviewer")
        db.commit()

    # Seed client product service
    existing_cps = cps_crud.list_by_tenant(db, TENANT_ID)
    if len(existing_cps) == 0:
        cps_entry = cps_crud.create_record(db, data={
            "name": "Payroll Automation", "category": "payroll",
            "description": "Automated payroll processing service",
            "version": "1.0", "currency": "INR", "approved_pricing": 7500000,
        }, client_company_id=TENANT_ID)
        db.commit()
        cps_catalog_id = str(cps_entry.id)
    else:
        cps_catalog_id = str(existing_cps[0].id)

    # Seed negotiation policy
    existing_policies = negotiation_policy.list_by_tenant(db, TENANT_ID)
    if len(existing_policies) == 0:
        negotiation_policy.create_policy(db, data=NegotiationPolicyCreate(
            product_service_catalog_id=cps_catalog_id,
            base_price_paise=7500000, currency="INR",
            pricing_unit="per_employee_per_month", max_discount_percent=15.0,
            min_approved_price_paise=6000000, approved_payment_terms="Net 30",
            contract_duration_months=12, offer_validity_days=30,
            approved_concessions=[], commercial_restrictions=[],
            human_approval_threshold=10.0, knowledge_version="1.0", status="APPROVED",
        ).model_dump(), client_company_id=TENANT_ID)
        db.commit()

    print("QA database seeded successfully")
finally:
    db.close()
engine.dispose()
"@

$seedScript | Set-Content -Path "$scriptDir\seed_qa_db.py" -Encoding UTF8
python "$scriptDir\seed_qa_db.py"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to seed QA database"
    exit 1
}
Write-Host "  [OK] QA database seeded" -ForegroundColor Green

# ---------------------------------------------------------------------------
# Step 2: Start backend server (uvicorn)
# ---------------------------------------------------------------------------
Write-Host "[2/6] Starting backend server..." -ForegroundColor Yellow

$backendProcess = Start-Process -FilePath "uvicorn" -ArgumentList "app.main:create_app --factory --host 127.0.0.1 --port 8000" -WorkingDirectory $backendDir -PassThru -WindowStyle Hidden
Write-Host "  Backend PID: $($backendProcess.Id)"

# Wait for backend to be ready
$backendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -Method GET -ErrorAction SilentlyContinue
        if ($response.StatusCode -eq 200) {
            $backendReady = $true
            break
        }
    } catch {
        # Server not ready yet
    }
}

if (-not $backendReady) {
    Write-Error "Backend server failed to start within 15 seconds"
    Stop-Process -Id $backendProcess.Id -Force
    exit 1
}
Write-Host "  [OK] Backend server ready" -ForegroundColor Green

# ---------------------------------------------------------------------------
# Step 3: Start frontend dev server
# ---------------------------------------------------------------------------
Write-Host "[3/6] Starting frontend server..." -ForegroundColor Yellow

$frontendProcess = Start-Process -FilePath "npm" -ArgumentList "run dev" -WorkingDirectory $frontendDir -PassThru -WindowStyle Hidden
Write-Host "  Frontend PID: $($frontendProcess.Id)"

# Wait for frontend to be ready
$frontendReady = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 1000
    try {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:5173" -Method GET -ErrorAction SilentlyContinue
        if ($response.StatusCode -eq 200) {
            $frontendReady = $true
            break
        }
    } catch {
        # Server not ready yet
    }
}

if (-not $frontendReady) {
    Write-Error "Frontend server failed to start within 60 seconds"
    Stop-Process -Id $backendProcess.Id -Force
    Stop-Process -Id $frontendProcess.Id -Force
    exit 1
}
Write-Host "  [OK] Frontend server ready" -ForegroundColor Green

# ---------------------------------------------------------------------------
# Step 4: Run Playwright browser tests
# ---------------------------------------------------------------------------
Write-Host "[4/6] Running Playwright browser tests..." -ForegroundColor Yellow

$playwrightResult = npx playwright test --project=chromium 2>&1
$exitCode = $LASTEXITCODE

Write-Host $playwrightResult

if ($exitCode -ne 0) {
    Write-Host "Browser tests FAILED" -ForegroundColor Red
} else {
    Write-Host "Browser tests PASSED" -ForegroundColor Green
}

# ---------------------------------------------------------------------------
# Step 5: Cleanup
# ---------------------------------------------------------------------------
Write-Host "[5/6] Cleaning up servers..." -ForegroundColor Yellow
Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
Write-Host "  [OK] Servers stopped"

# Clean up temp files
if (Test-Path "$scriptDir\seed_qa_db.py") {
    Remove-Item "$scriptDir\seed_qa_db.py" -Force
}

# ---------------------------------------------------------------------------
# Step 6: Report
# ---------------------------------------------------------------------------
Write-Host "[6/6] Test Report" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
if ($exitCode -eq 0) {
    Write-Host "RESULT: PASS - All browser acceptance tests passed" -ForegroundColor Green
} else {
    Write-Host "RESULT: FAIL - Browser acceptance tests failed" -ForegroundColor Red
}
Write-Host "Screenshots and traces saved to frontend/playwright/"
Write-Host ""

exit $exitCode