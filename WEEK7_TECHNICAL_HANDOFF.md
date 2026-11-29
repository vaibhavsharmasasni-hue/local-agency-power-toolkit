# Week 7 Technical Handoff Specification (021-R19)

**Status:** Implementation-Ready Specification  
**From:** Week 6 Certified Telephony Team  
**To:** Week 7 Financial Operations Team  
**Date:** 2026-11-30  
**Classification:** Internal — Handoff Documentation Only

---

## ⚠️ IMPORTANT NOTICE

**This is a TECHNICAL HANDOFF DOCUMENT ONLY.**  
No Week 7 implementation has been started. No commercial activation. No live payments.  
Week 7 work requires separate owner authorization before beginning.

---

## Week 7 Scope: Financial Operations & AI Coaching

### Stages P-01 through P-08

| Stage | ID | Name | Description |
|-------|-----|------|-------------|
| P-01 | Payment Verification | Verify simulated payment transactions, webhook handling, idempotency |
| P-02 | Revenue Ledger | Immutable append-only revenue ledger with audit trail |
| P-03 | Subscription & Invoice Management | Recurring billing, invoice generation, payment schedules |
| P-04 | Commission Calculation | Multi-tier commission rules, split calculations, payout schedules |
| P-05 | Refund & Reconciliation | Refund processing, chargeback handling, ledger reconciliation |
| P-06 | Revenue Analytics | Dashboards, cohort analysis, forecasting, anomaly detection |
| P-07 | AI Sales Expert Performance Coaching | Call analysis, objection pattern mining, coaching recommendations |
| P-08 | Connected Simulated Payment Acceptance | End-to-end payment flow with telephony integration |

---

## P-01: Payment Verification

### Database Models
```python
# app/models/payment.py
class PaymentTransaction(Base):
    id: UUIDPk
    tenant_id: Mapped[str] = mapped_column(ForeignKey("client_companies.id"))
    call_record_id: Mapped[UUID] = mapped_column(ForeignKey("call_records.id"), nullable=True)
    amount_cents: Mapped[int]  # INR paise
    currency: Mapped[str] = mapped_column(default="INR")
    status: Mapped[str]  # PENDING, COMPLETED, FAILED, REFUNDED
    provider: Mapped[str] = mapped_column(default="SIMULATED")  # SIMULATED, RAZORPAY, STRIPE
    provider_transaction_id: Mapped[str] = mapped_column(nullable=True)
    idempotency_key: Mapped[str] = mapped_column(unique=True, index=True)
    metadata: Mapped[dict] = mapped_column(default={})
    created_at: Mapped[CreatedUtc]
    completed_at: Mapped[datetime] = mapped_column(nullable=True)

class PaymentWebhookEvent(Base):
    id: UUIDPk
    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("payment_transactions.id"))
    event_type: Mapped[str]  # payment.captured, payment.failed, refund.processed
    payload: Mapped[dict]
    signature_verified: Mapped[bool]
    processed_at: Mapped[CreatedUtc]
```

### API Contracts
```
POST   /api/v1/payments/verify           # Verify payment for completed call
GET    /api/v1/payments/{id}             # Get payment details
POST   /api/v1/payments/webhook          # Provider webhook endpoint
GET    /api/v1/payments                  # List payments (paginated, filtered)
```

### Security Controls
- Idempotency key required for all payment creation
- Webhook signature verification (HMAC-SHA256)
- Tenant isolation on all queries
- CSRF protection on mutating endpoints
- Reviewer authentication required
- Amount validation: positive, within campaign budget limits

### Dependencies
- Existing: CallRecord, Campaign, ScheduledCallJob
- New: PaymentTransaction, PaymentWebhookEvent
- Simulation-only: No external payment provider integration

### Acceptance Tests
- Payment verified for completed call with correct amount
- Duplicate idempotency key rejected
- Webhook signature verification enforced
- Tenant isolation verified
- Failed payment status correctly recorded
- Refund initiation creates reversal entry

---

## P-02: Revenue Ledger

### Database Models
```python
# app/models/revenue_ledger.py
class RevenueLedgerEntry(Base):
    id: UUIDPk
    tenant_id: Mapped[str] = mapped_column(ForeignKey("client_companies.id"))
    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("payment_transactions.id"))
    entry_type: Mapped[str]  # REVENUE, REFUND, ADJUSTMENT, COMMISSION
    amount_cents: Mapped[int]  # Signed: positive for revenue, negative for refund
    running_balance_cents: Mapped[int]
    description: Mapped[str]
    correlation_id: Mapped[str] = mapped_column(index=True)
    created_at: Mapped[CreatedUtc]
    # Immutable - no update/delete allowed

class RevenueLedgerSnapshot(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    as_of_date: Mapped[date]
    total_revenue_cents: Mapped[int]
    total_refunds_cents: Mapped[int]
    net_revenue_cents: Mapped[int]
    entry_count: Mapped[int]
    created_at: Mapped[CreatedUtc]
```

### API Contracts
```
GET    /api/v1/revenue/ledger              # Paginated ledger entries
GET    /api/v1/revenue/ledger/summary      # Current balance, period totals
GET    /api/v1/revenue/ledger/snapshots    # Historical snapshots
```

### Security Controls
- Append-only: no UPDATE/DELETE on RevenueLedgerEntry
- Tenant isolation
- Reviewer authentication required
- Correlation ID required for audit trail

### Dependencies
- PaymentTransaction (P-01)
- Reviewer authentication

### Acceptance Tests
- Ledger entry created for every payment
- Running balance correct after each entry
- Snapshot matches sum of entries
- Immutable - update/delete attempts rejected
- Tenant isolation enforced

---

## P-03: Subscription & Invoice Management

### Database Models
```python
# app/models/subscription.py
class SubscriptionPlan(Base):
    id: UUIDPk
    name: Mapped[str]
    description: Mapped[str]
    amount_cents: Mapped[int]  # Per period
    currency: Mapped[str] = mapped_column(default="INR")
    billing_cycle: Mapped[str]  # MONTHLY, QUARTERLY, ANNUAL
    features: Mapped[list] = mapped_column(default=[])
    is_active: Mapped[bool] = mapped_column(default=True)

class CustomerSubscription(Base):
    id: UUIDPk
    tenant_id: Mapped[str] = mapped_column(ForeignKey("client_companies.id"))
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("subscription_plans.id"))
    status: Mapped[str]  # ACTIVE, PAUSED, CANCELLED, PAST_DUE
    current_period_start: Mapped[datetime]
    current_period_end: Mapped[datetime]
    cancel_at_period_end: Mapped[bool] = mapped_column(default=False)
    metadata: Mapped[dict] = mapped_column(default={})

class Invoice(Base):
    id: UUIDPk
    subscription_id: Mapped[UUID] = mapped_column(ForeignKey("customer_subscriptions.id"))
    amount_cents: Mapped[int]
    currency: Mapped[str]
    status: Mapped[str]  # DRAFT, OPEN, PAID, VOID, UNCOLLECTIBLE
    invoice_number: Mapped[str] = mapped_column(unique=True)
    period_start: Mapped[datetime]
    period_end: Mapped[datetime]
    due_date: Mapped[datetime]
    paid_at: Mapped[datetime] = mapped_column(nullable=True)
    pdf_url: Mapped[str] = mapped_column(nullable=True)
    metadata: Mapped[dict] = mapped_column(default={})
```

### API Contracts
```
POST   /api/v1/subscriptions               # Create subscription
GET    /api/v1/subscriptions/{id}          # Get subscription
PATCH  /api/v1/subscriptions/{id}          # Update (pause, cancel, change plan)
POST   /api/v1/invoices                    # Generate invoice
GET    /api/v1/invoices/{id}               # Get invoice
POST   /api/v1/invoices/{id}/pay           # Mark invoice paid
GET    /api/v1/invoices                    # List invoices
```

### Security Controls
- Tenant isolation
- Reviewer authentication
- CSRF protection
- Invoice number uniqueness per tenant

### Dependencies
- ClientCompany, PaymentTransaction

### Acceptance Tests
- Subscription created with correct billing cycle
- Invoice generated at period end
- Payment marks invoice PAID
- Cancellation at period end works
- Proration calculated correctly

---

## P-04: Commission Calculation

### Database Models
```python
# app/models/commission.py
class CommissionRule(Base):
    id: UUIDPk
    tenant_id: Mapped[str] = mapped_column(ForeignKey("client_companies.id"))
    name: Mapped[str]
    rule_type: Mapped[str]  # FLAT_RATE, TIERED, VOLUME_BASED, SPLIT
    config: Mapped[dict]  # JSON config for rule parameters
    is_active: Mapped[bool] = mapped_column(default=True)
    effective_from: Mapped[datetime]
    effective_to: Mapped[datetime] = mapped_column(nullable=True)

class CommissionCalculation(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    rule_id: Mapped[UUID] = mapped_column(ForeignKey("commission_rules.id"))
    call_record_id: Mapped[UUID] = mapped_column(ForeignKey("call_records.id"))
    payment_transaction_id: Mapped[UUID] = mapped_column(ForeignKey("payment_transactions.id"))
    gross_amount_cents: Mapped[int]
    commission_amount_cents: Mapped[int]
    split_details: Mapped[dict] = mapped_column(default={})  # For split commissions
    status: Mapped[str]  # PENDING, APPROVED, PAID, CLAWED_BACK
    calculated_at: Mapped[CreatedUtc]
    approved_at: Mapped[datetime] = mapped_column(nullable=True)
    paid_at: Mapped[datetime] = mapped_column(nullable=True)
```

### API Contracts
```
POST   /api/v1/commissions/rules           # Create commission rule
GET    /api/v1/commissions/rules           # List rules
POST   /api/v1/commissions/calculate       # Trigger calculation for period
GET    /api/v1/commissions                 # List calculations
PATCH  /api/v1/commissions/{id}/approve    # Approve for payout
GET    /api/v1/commissions/payouts         # Payout schedule
```

### Security Controls
- Tenant isolation
- Reviewer authentication for rule management
- Commission approval requires reviewer auth
- Audit trail for all changes

### Dependencies
- CallRecord, PaymentTransaction, ReviewerAccount

### Acceptance Tests
- Flat rate commission calculated correctly
- Tiered commission applies correct brackets
- Split commission divides per config
- Clawback on refund works
- Payout schedule matches approved commissions

---

## P-05: Refund & Reconciliation

### Database Models
```python
# app/models/refund.py
class RefundRequest(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    payment_transaction_id: Mapped[UUID] = mapped_column(ForeignKey("payment_transactions.id"))
    amount_cents: Mapped[int]
    reason: Mapped[str]  # CUSTOMER_REQUEST, DUPLICATE, FRAUD, OTHER
    status: Mapped[str]  # PENDING, APPROVED, REJECTED, PROCESSING, COMPLETED
    requested_by: Mapped[str] = mapped_column(ForeignKey("reviewer_accounts.id"))
    approved_by: Mapped[str] = mapped_column(ForeignKey("reviewer_accounts.id"), nullable=True)
    provider_refund_id: Mapped[str] = mapped_column(nullable=True)
    metadata: Mapped[dict] = mapped_column(default={})
    created_at: Mapped[CreatedUtc]
    processed_at: Mapped[datetime] = mapped_column(nullable=True)

class ReconciliationReport(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    period_start: Mapped[date]
    period_end: Mapped[date]
    total_payments_cents: Mapped[int]
    total_refunds_cents: Mapped[int]
    total_commissions_cents: Mapped[int]
    net_revenue_cents: Mapped[int]
    ledger_balance_cents: Mapped[int]
    discrepancy_cents: Mapped[int]
    status: Mapped[str]  # MATCHED, DISCREPANCY, INVESTIGATING
    generated_at: Mapped[CreatedUtc]
```

### API Contracts
```
POST   /api/v1/refunds                   # Request refund
GET    /api/v1/refunds/{id}              # Get refund status
PATCH  /api/v1/refunds/{id}/approve      # Approve refund
POST   /api/v1/reconciliation/generate   # Generate reconciliation report
GET    /api/v1/reconciliation/reports    # List reports
```

### Security Controls
- Tenant isolation
- Reviewer authentication required for approval
- Refund amount cannot exceed original payment
- Double-refund prevention

### Dependencies
- PaymentTransaction, RevenueLedgerEntry

### Acceptance Tests
- Refund requested for valid payment
- Refund approved creates ledger reversal
- Refund amount validated
- Reconciliation report matches ledger
- Discrepancy detection works

---

## P-06: Revenue Analytics

### Database Models
```python
# app/models/revenue_analytics.py
class RevenueMetric(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    metric_name: Mapped[str]  # MRR, ARR, churn_rate, ltv, cac, etc.
    value: Mapped[float]
    period: Mapped[str]  # DAILY, WEEKLY, MONTHLY, QUARTERLY
    period_start: Mapped[date]
    period_end: Mapped[date]
    dimensions: Mapped[dict] = mapped_column(default={})  # campaign, channel, etc.
    calculated_at: Mapped[CreatedUtc]

class RevenueForecast(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    forecast_period: Mapped[str]  # NEXT_MONTH, NEXT_QUARTER, NEXT_YEAR
    predicted_revenue_cents: Mapped[int]
    confidence_interval: Mapped[dict]  # {lower: int, upper: int}
    model_version: Mapped[str]
    generated_at: Mapped[CreatedUtc]
```

### API Contracts
```
GET    /api/v1/analytics/revenue/summary     # Key metrics
GET    /api/v1/analytics/revenue/timeseries  # Time series data
GET    /api/v1/analytics/revenue/cohorts     # Cohort analysis
GET    /api/v1/analytics/revenue/forecast    # Forecast
GET    /api/v1/analytics/revenue/anomalies   # Anomaly detection
```

### Security Controls
- Tenant isolation
- Reviewer authentication
- No PII in analytics

### Dependencies
- RevenueLedgerEntry, PaymentTransaction, CommissionCalculation

### Acceptance Tests
- MRR calculated correctly from subscriptions
- Churn rate matches manual calculation
- Cohort retention curves accurate
- Forecast within confidence interval
- Anomalies flagged correctly

---

## P-07: AI Sales Expert Performance Coaching

### Database Models
```python
# app/models/coaching.py
class CallAnalysis(Base):
    id: UUIDPk
    call_record_id: Mapped[UUID] = mapped_column(ForeignKey("call_records.id"))
    tenant_id: Mapped[str]
    overall_score: Mapped[float]  # 0-100
    categories: Mapped[dict]  # {discovery: 85, objection_handling: 70, ...}
    strengths: Mapped[list] = mapped_column(default=[])
    improvements: Mapped[list] = mapped_column(default=[])
    key_moments: Mapped[list] = mapped_column(default=[])  # Timestamped highlights
    transcript_analysis: Mapped[dict] = mapped_column(default={})
    generated_at: Mapped[CreatedUtc]

class CoachingRecommendation(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    call_analysis_id: Mapped[UUID] = mapped_column(ForeignKey("call_analyses.id"))
    category: Mapped[str]  # OBJECTION_HANDLING, DISCOVERY, CLOSING, etc.
    priority: Mapped[str]  # HIGH, MEDIUM, LOW
    title: Mapped[str]
    description: Mapped[str]
    example_good: Mapped[str] = mapped_column(nullable=True)
    example_bad: Mapped[str] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(default="PENDING")  # PENDING, ACKNOWLEDGED, COMPLETED
    created_at: Mapped[CreatedUtc]

class CoachingSession(Base):
    id: UUIDPk
    tenant_id: Mapped[str]
    reviewer_id: Mapped[UUID] = mapped_column(ForeignKey("reviewer_accounts.id"))
    recommendations: Mapped[list]  # List of CoachingRecommendation IDs
    notes: Mapped[str] = mapped_column(nullable=True)
    completed_at: Mapped[datetime] = mapped_column(nullable=True)
```

### API Contracts
```
POST   /api/v1/coaching/analyze            # Analyze call (async)
GET    /api/v1/coaching/analyses           # List analyses
GET    /api/v1/coaching/recommendations    # Get recommendations
POST   /api/v1/coaching/sessions           # Create coaching session
PATCH  /api/v1/coaching/recommendations/{id}/acknowledge
```

### Security Controls
- Tenant isolation
- Reviewer authentication
- Call transcript access controlled

### Dependencies
- CallRecord, CallRecord.transcript, SalesExpert conversation logic

### Acceptance Tests
- Call analysis generates scores per category
- Recommendations are specific and actionable
- Coaching session tracks progress
- Integration with call history works

---

## P-08: Connected Simulated Payment Acceptance

### End-to-End Flow
```
1. Campaign → Prospect → Contact → Consent (existing)
2. Scheduler Job → Mock Call → Audio Pipeline → Call Outcome (existing)
3. Call Outcome COMPLETED → Payment Verification (NEW P-01)
4. Payment Verified → Revenue Ledger Entry (NEW P-02)
5. Commission Calculation Triggered (NEW P-04)
6. Analytics Updated (NEW P-06)
7. Call Analysis for Coaching (NEW P-07)
```

### Integration Points
- `CallRecord.outcome == "COMPLETED"` triggers payment verification
- Payment amount from campaign configuration or deal value
- Correlation ID propagated through all stages
- Audit trail connects call → payment → ledger → commission

### Acceptance Tests
- Full workflow executes without manual intervention
- Payment verified for completed call
- Ledger entry created with correlation ID
- Commission calculated and pending approval
- Coaching analysis generated
- All records queryable by correlation ID

---

## Cross-Cutting Concerns

### Simulation-Only Financial Transactions
- **No real payment providers** integrated
- All payments simulated via `SIMULATED` provider
- Webhook simulation for testing
- Idempotency keys for all financial operations

### Database Migrations Required
- 042_payment_transactions.sql
- 043_revenue_ledger.sql
- 044_subscriptions.sql
- 045_commissions.sql
- 046_refunds.sql
- 047_coaching.sql

### Security Baseline (Inherited from Week 6)
- Tenant isolation on all models
- Reviewer authentication required
- CSRF protection on mutations
- Audit logging on all financial events
- Idempotency keys for all payment operations
- Correlation ID propagation

### Frontend Workspaces (New)
- `/payments` - Payment verification & history
- `/revenue` - Ledger, analytics, forecasting
- `/subscriptions` - Subscription & invoice management
- `/commissions` - Commission rules & payouts
- `/coaching` - AI coaching dashboard

---

## Acceptance Criteria Summary

| Stage | Must Pass |
|-------|-----------|
| P-01 | Payment verification for completed calls; idempotency; webhook handling |
| P-02 | Immutable ledger; running balance; snapshots; tenant isolation |
| P-03 | Subscription lifecycle; invoice generation; payment matching |
| P-04 | Commission rules; calculation; splits; approval workflow |
| P-05 | Refund requests; approval; ledger reversal; reconciliation |
| P-06 | Metrics accuracy; cohort analysis; forecasting; anomalies |
| P-07 | Call analysis; recommendations; coaching sessions |
| P-08 | End-to-end workflow with correlation ID trace |

---

## Constraints Preserved

- Exactly two core AI agents (Lead Hunter, Sales Expert)
- INR 0 additional expenditure
- No paid dependencies
- No live calls/payments
- No Sellbird activation
- No production deployment
- No destructive Git operations
- Simulation-only financial transactions

---

## Evidence Package Location

All verification artifacts from Week 6 (021-R19) are in:
- `VAM_R19_FINAL_CERTIFICATION.zip` (Desktop)
- Git checkpoint: `HEAD` with all Week 6 certifications
- Database: `qa_integration.db` with verified workflow data

---

**Next Step:** ChatGPT independent review of certification evidence before Week 7 implementation begins.