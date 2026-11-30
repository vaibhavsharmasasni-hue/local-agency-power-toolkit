import zipfile
import os

files_to_zip = [
    ('MASTER_ROADMAP.md', 'D:/vam ai agency/MASTER_ROADMAP.md'),
    ('WEEK_5_ACCEPTANCE.md', 'D:/vam ai agency/WEEK_5_ACCEPTANCE.md'),
    ('WEEK_6_ACCEPTANCE.md', 'D:/vam ai agency/WEEK_6_ACCEPTANCE.md'),
    ('KILO_LEARNINGS.md', 'D:/vam ai agency/KILO_LEARNINGS.md'),
    ('DEFECT_REGISTER.md', 'D:/vam ai agency/backend/tests/DEFECT_REGISTER.md'),
    ('pytest_reconciliation.py', 'D:/vam ai agency/backend/scripts/pytest_reconciliation.py'),
    ('verify_connected_workflow.py', 'D:/vam ai agency/backend/scripts/verify_connected_workflow.py'),
    ('frontend_certification.py', 'D:/vam ai agency/backend/scripts/frontend_certification.py'),
    ('rotate_qa_password.py', 'D:/vam ai agency/backend/scripts/rotate_qa_password.py'),
    ('benchmark.py', 'D:/vam ai agency/backend/scripts/benchmark.py'),
    ('quality_gate.py', 'D:/vam ai agency/backend/scripts/quality_gate.py'),
    ('validate_test_data.py', 'D:/vam ai agency/backend/scripts/validate_test_data.py'),
    ('deployment_check.py', 'D:/vam ai agency/backend/scripts/deployment_check.py'),
    ('profiler.py', 'D:/vam ai agency/backend/scripts/profiler.py'),
    ('generate_docs.py', 'D:/vam ai agency/backend/scripts/generate_docs.py'),
    ('factory.py', 'D:/vam ai agency/backend/tests/fixtures/factory.py'),
    ('payment.py', 'D:/vam ai agency/backend/app/models/payment.py'),
    ('payments.py', 'D:/vam ai agency/backend/app/api/v1/payments.py'),
    ('revenue.py', 'D:/vam ai agency/backend/app/api/v1/revenue.py'),
    ('042_payment_transactions.sql', 'D:/vam ai agency/backend/app/migrations/042_payment_transactions.sql'),
    ('043_revenue_ledger.sql', 'D:/vam ai agency/backend/app/migrations/043_revenue_ledger.sql'),
    ('test_reconciliation_report.json', 'D:/vam ai agency/backend/test_reconciliation_report.json'),
    ('workflow_verification_report.json', 'D:/vam ai agency/backend/workflow_verification_report.json'),
    ('frontend_certification_report.json', 'D:/vam ai agency/backend/frontend_certification_report.json'),
    ('VOICE_QUALITY_RESIDUALS_REPORT.md', 'D:/vam ai agency/backend/VOICE_QUALITY_RESIDUALS_REPORT.md'),
    ('kilo_upgrades_report_r19.json', 'D:/vam ai agency/backend/kilo_upgrades_report_r19.json'),
    ('WEEK7_TECHNICAL_HANDOFF.md', 'D:/vam ai agency/backend/WEEK7_TECHNICAL_HANDOFF.md'),
]

output_path = 'C:/Users/User/Desktop/VAM_022_R1_EVIDENCE.zip'

with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
    for arcname, filepath in files_to_zip:
        if os.path.exists(filepath):
            zf.write(filepath, arcname)
            print(f'Added: {arcname}')
        else:
            print(f'Missing: {filepath}')

print(f'ZIP created at {output_path}')
print(f'Size: {os.path.getsize(output_path)} bytes')