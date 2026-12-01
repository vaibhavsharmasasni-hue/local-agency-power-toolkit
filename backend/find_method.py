with open('tests/test_connected_sales_business_acceptance.py', 'r') as f:
    lines = f.readlines()
for i, line in enumerate(lines):
    if 'def test_successful_sales_simulation' in line:
        print('Method starts at line', i+1)
        start = i + 1
        break
for i in range(start, len(lines)):
    stripped = lines[i].strip()
    if stripped and not lines[i].startswith('        ') and not lines[i].startswith('    #'):
        print('Method ends at line', i+1, ':', lines[i][:60])
        break