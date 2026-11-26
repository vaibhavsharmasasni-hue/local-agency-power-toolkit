import os

pages_dir = r"D:\vam ai agency\frontend\src\pages"

# Delete all problematic page files
files_to_delete = [
    "CandidateDetails.tsx",
    "CandidateDetails_NEW.tsx",
    "CandidateDetails_NEW2.tsx",
    "ResearchCandidates.tsx",
    "ResearchLeads.tsx",
    "ResearchActivities.tsx",
    "ResearchJobs.tsx",
]

for f in files_to_delete:
    path = os.path.join(pages_dir, f)
    try:
        os.remove(path)
        print(f"Deleted: {f}")
    except FileNotFoundError:
        print(f"Not found: {f}")

print("Cleanup complete")