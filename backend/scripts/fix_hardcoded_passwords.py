#!/usr/bin/env python3
import re

scripts = [
    'backend/scripts/frontend_certification.py',
    'backend/scripts/inspect_frontend.py',
    'backend/scripts/inspect_all_workspaces.py',
    'backend/scripts/inspect_remaining.py',
    'backend/scripts/inspect_last_two.py',
    'backend/scripts/workspace_screenshot_capture.py',
    'backend/scripts/security_closure.py',
]

for script in scripts:
    path = f'D:/vam ai agency/{script}'
    with open(path, 'r') as f:
        content = f.read()
    
    # Replace the hardcoded password
    content = content.replace(
        'Peqsb%Yl*juAdqmA@BGI',
        'os.environ.get("QA_REVIEWER_PASSWORD", "")'
    )
    content = content.replace(
        '"Peqsb%Yl*juAdqmA@BGI"',
        'os.environ.get("QA_REVIEWER_PASSWORD", "")'
    )
    
    # Add os import if not present
    if 'import os' not in content[:200]:
        content = 'import os\n' + content
    
    with open(path, 'w') as f:
        f.write(content)
    print('Fixed:', script)