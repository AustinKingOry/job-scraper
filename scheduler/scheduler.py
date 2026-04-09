"""
Scheduler — runs scrape + match jobs automatically on a cron.

Integrated into FastAPI via lifespan. Also runnable standalone:
    python scheduler.py

Default schedule:
  - Scrape    : every 6 hours
  - AI match  : 10 minutes after each scrape (gives scraper time to finish)
  - Cleanup   : daily at midnight (removes old dismissed jobs)
"""

import os
import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from dotenv import load_dotenv
from sqlalchemy import and_

from database import SessionLocal, JobModel
from scrapers import run_all
from matcher import score_unscored_jobs
from cv_loader import load_cv, CV_PATH

load_dotenv()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("scheduler")

# ── Configurable via .env ─────────────────────────────────────────────────────
SCRAPE_KEYWORDS = os.getenv("SCRAPE_KEYWORDS", "software engineer")
SCRAPE_LOCATION = os.getenv("SCRAPE_LOCATION", "Nairobi")
SCRAPE_EVERY_HOURS = int(os.getenv("SCRAPE_EVERY_HOURS", "6"))
MATCH_LIMIT = int(os.getenv("MATCH_LIMIT", "50"))
CLEANUP_AFTER_DAYS = int(os.getenv("CLEANUP_AFTER_DAYS", "30"))


# ── Job functions ─────────────────────────────────────────────────────────────

def job_scrape():
    """Scrape all sources and save new jobs to DB."""
    log.info(f"[Scrape] Starting — keywords='{SCRAPE_KEYWORDS}' location='{SCRAPE_LOCATION}'")
    try:
        jobs = run_all(keywords=SCRAPE_KEYWORDS, location=SCRAPE_LOCATION)
        db = SessionLocal()
        new = 0
        for job in jobs:
            exists = db.query(JobModel).filter(JobModel.url == job.url).first()
            if not exists:
                db.add(JobModel(
                    title=job.title,
                    company=job.company,
                    location=job.location,
                    url=job.url,
                    source=job.source,
                    description=job.description,
                    salary=job.salary,
                    job_type=job.job_type,
                    posted_at=job.posted_at,
                ))
                new += 1
        db.commit()
        db.close()
        log.info(f"[Scrape] Done — {len(jobs)} found, {new} new")
    except Exception as e:
        log.error(f"[Scrape] Failed: {e}")


def job_match():
    """Score all unscored jobs against the CV."""
    try:
        load_cv()  # verify CV exists before burning API tokens
    except (FileNotFoundError, ValueError) as e:
        log.warning(f"[Match] Skipping — {e}")
        return

    log.info(f"[Match] Scoring up to {MATCH_LIMIT} unscored jobs…")
    try:
        result = score_unscored_jobs(limit=MATCH_LIMIT)
        log.info(f"[Match] {result['message']} (errors: {result['errors']})")
    except Exception as e:
        log.error(f"[Match] Failed: {e}")


def job_cleanup():
    """
    Remove dismissed jobs and unscored jobs older than CLEANUP_AFTER_DAYS.
    Keeps the DB lean and the dashboard fast.
    """
    log.info("[Cleanup] Running…")
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(days=CLEANUP_AFTER_DAYS)

        # Delete dismissed jobs
        dismissed = db.query(JobModel).filter(JobModel.is_dismissed == True)
        n_dismissed = dismissed.count()
        dismissed.delete(synchronize_session=False)

        # Delete old unscored jobs (no match score + scraped long ago)
        stale = db.query(JobModel).filter(
            and_(
                JobModel.match_score == None,
                JobModel.scraped_at < cutoff,
                JobModel.is_saved == False,
            )
        )
        n_stale = stale.count()
        stale.delete(synchronize_session=False)

        db.commit()
        log.info(f"[Cleanup] Removed {n_dismissed} dismissed + {n_stale} stale jobs")
    except Exception as e:
        log.error(f"[Cleanup] Failed: {e}")
    finally:
        db.close()


# ── Scheduler factory ─────────────────────────────────────────────────────────

def create_scheduler() -> BackgroundScheduler:
    """Create and configure the scheduler. Call .start() to activate."""
    scheduler = BackgroundScheduler(timezone="Africa/Nairobi")

    # Scrape every N hours
    scheduler.add_job(
        job_scrape,
        trigger=IntervalTrigger(hours=SCRAPE_EVERY_HOURS),
        id="scrape",
        name=f"Scrape every {SCRAPE_EVERY_HOURS}h",
        replace_existing=True,
        next_run_time=datetime.now(),  # run immediately on startup
    )

    # Match 10 minutes after each scrape cycle
    scheduler.add_job(
        job_match,
        trigger=IntervalTrigger(hours=SCRAPE_EVERY_HOURS, start_date=datetime.now() + timedelta(minutes=10)),
        id="match",
        name="AI match (offset +10min)",
        replace_existing=True,
    )

    # Cleanup at midnight Nairobi time
    scheduler.add_job(
        job_cleanup,
        trigger=CronTrigger(hour=0, minute=0),
        id="cleanup",
        name="Daily cleanup at midnight",
        replace_existing=True,
    )

    return scheduler


# ── Standalone entry point ────────────────────────────────────────────────────

if __name__ == "__main__":
    import time

    print("=" * 50)
    print("JobRadar Scheduler — standalone mode")
    print(f"  Keywords : {SCRAPE_KEYWORDS}")
    print(f"  Location : {SCRAPE_LOCATION}")
    print(f"  Scrape   : every {SCRAPE_EVERY_HOURS} hours")
    print(f"  CV       : {CV_PATH}")
    print("=" * 50)
    print("Press Ctrl+C to stop.\n")

    scheduler = create_scheduler()
    scheduler.start()

    try:
        while True:
            time.sleep(60)
            jobs = scheduler.get_jobs()
            for j in jobs:
                print(f"  [{j.name}] next run: {j.next_run_time.strftime('%H:%M:%S')}")
    except KeyboardInterrupt:
        print("\nShutting down scheduler…")
        scheduler.shutdown()
