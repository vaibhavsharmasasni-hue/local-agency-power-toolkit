with open('scripts/cross_module_record_validation.py', 'rb') as f:
    content = f.read()

# Check for tabs
if b'\t' in content:
    print('TABS FOUND!')
    for i, line in enumerate(content.split(b'\n')):
        if b'\t' in line:
            print(f'Line {i+1}: {line}')
else:
    print('No tabs found')

# Check line 255 in detail
lines = content.split(b'\n')
line = lines[254]
print(f'Line 255: {line}')
for j, c in enumerate(line):
    char = chr(c) if 32 <= c < 127 else '?'
    print(f'  [{j}] = {c} ({char})')