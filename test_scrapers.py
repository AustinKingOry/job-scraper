"""
Quick test — run this to verify the scrapers work.

    python test_scrapers.py

You can change KEYWORDS and LOCATION to match your profile.
"""

import json
from scrapers import run_all, run_selected

KEYWORDS = "software engineer"   # ← change to your job title
LOCATION = "Nairobi"             # ← change if needed


def main():
    print(f"Searching for: '{KEYWORDS}' in '{LOCATION}'\n{'='*50}")

    # Run all scrapers
    jobs = run_all(keywords=KEYWORDS, location=LOCATION)

    # Print results
    for job in jobs:
        print(f"\n[{job.source}] {job.title}")
        print(f"  Company : {job.company or 'N/A'}")
        print(f"  Location: {job.location or 'N/A'}")
        print(f"  Salary  : {job.salary or 'N/A'}")
        print(f"  Posted  : {job.posted_at or 'N/A'}")
        print(f"  URL     : {job.url}")

    # Save to JSON for inspection
    with open("jobs_output.json", "w") as f:
        json.dump([j.to_dict() for j in jobs], f, indent=2)

    print(f"\n{'='*50}")
    print(f"Saved {len(jobs)} jobs to jobs_output.json")


if __name__ == "__main__":
    main()
