with open('scripts/cross_module_record_validation.py', 'r') as f:
    lines = f.readlines()

# Fix line 254 (index 253) - closing brace should be indented
if lines[253].strip() == '}':
    lines[253] = '        }\n'
    print(f'Fixed line 254')

with open('scripts/cross_module_record_validation.py', 'w') as f:
    f.writelines(lines)

print('Done')