#!/usr/bin/env python3
import pytest
import sys
import json

# Configure pytest
sys.argv = ['pytest', '--collect-only', '-q', '--tb=no']

# Run collection
exit_code = pytest.main()

# Also get detailed collection with nodeids
sys.argv = ['pytest', '--collect-only', '--co', '-q']
# We need to capture the output differently

# Let's use a different approach - collect via pytest API
from _pytest.config import Config
from _pytest.nodes import Collector
from _pytest.main import Session

# Actually let's just run pytest with --collect-only and capture stdout
import subprocess
result = subprocess.run([
    sys.executable, '-m', 'pytest', 
    '--collect-only', '-q', 
    '--tb=no',
    '-o', 'asyncio_default_fixture_loop_scope=function',
    '-o', 'asyncio_default_test_loop_scope=function'
], capture_output=True, text=True, cwd='D:/vam ai agency/backend')

with open('collection_manifest.txt', 'w') as f:
    f.write(result.stdout)
    f.write(result.stderr)

print(f"Exit code: {result.returncode}")
print(f"Lines collected: {len(result.stdout.splitlines())}")