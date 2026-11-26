import os
pages_dir = r"D:\vam ai agency\frontend\src\pages"

# Remove all remaining problematic tsx files
for f in os.listdir(pages_dir):
    if f.endswith('.tsx'):
        os.remove(os.path.join(pages_dir, f))
        print(f"Deleted: {f}")
print("All tsx files deleted")