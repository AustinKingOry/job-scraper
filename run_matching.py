"""
Run AI matching from the command line — no server needed.

Usage:
    # Score all unscored jobs (up to 50)
    python run_matching.py

    # Score up to 100 jobs
    python run_matching.py --limit 100

    # Re-score a specific job by ID
    python run_matching.py --job-id 42
"""

import argparse
from matcher import score_unscored_jobs, rescore_job_by_id
from cv_loader import load_cv, CV_PATH


def main():
    parser = argparse.ArgumentParser(description="Score jobs against your CV using Claude AI.")
    parser.add_argument("--limit",  type=int, default=50, help="Max jobs to score (default: 50)")
    parser.add_argument("--job-id", type=int, default=None, help="Re-score a specific job by ID")
    args = parser.parse_args()

    # Verify CV is loaded before spending API tokens
    try:
        cv = load_cv()
        print(f"✅ CV loaded from {CV_PATH} ({len(cv)} chars)")
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ {e}")
        return

    if args.job_id:
        print(f"\nRe-scoring job ID {args.job_id}...")
        try:
            result = rescore_job_by_id(args.job_id)
            print(f"\n✅ Score: {result['match_score']}/10")
            print(f"\n{result['match_reason']}")
        except ValueError as e:
            print(f"❌ {e}")
    else:
        print(f"\nScoring up to {args.limit} unscored jobs...\n")
        result = score_unscored_jobs(limit=args.limit)
        print(f"\n✅ {result['message']}")
        if result["errors"]:
            print(f"⚠️  {result['errors']} errors — check output above for details.")


if __name__ == "__main__":
    main()
