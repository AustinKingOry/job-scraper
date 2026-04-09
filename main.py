"""
FastAPI backend for the personal job scraper.

Run with:
    uvicorn main:app --reload

API docs available at: http://localhost:8000/docs
"""

from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db, create_tables, JobModel, SearchModel
from schemas import (
    ScrapeRequest, ScrapeResponse,
    JobOut, JobActionRequest, StatsOut
)
from contextlib import asynccontextmanager

from scrapers import run_all, run_selected, Job
from matcher import score_unscored_jobs, rescore_job_by_id
from cv_loader import cv_preview, cv_status, save_cv_text, save_cv_from_pdf
from scheduler import create_scheduler


@asynccontextmanager
async def lifespan(app):
    create_tables()
    print("✅ Database ready")
    scheduler = create_scheduler()
    scheduler.start()
    print("✅ Scheduler started")
    yield
    scheduler.shutdown(wait=False)
    print("Scheduler stopped")


app = FastAPI(
    title="Personal Job Scraper API",
    description="Scrape, store, and match jobs from LinkedIn, Indeed, Brighter Monday & MyJobMag.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5500",
        "null",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {
        "status": "ok",
        "time": datetime.utcnow().isoformat(),
        "cv_loaded": cv_preview(),
    }


# ── AI Matching ───────────────────────────────────────────────────────────────

@app.post("/match")
def match_jobs(
    background_tasks: BackgroundTasks,
    limit: int = Query(50, description="Max jobs to score in one run"),
):
    """Score all unscored jobs against your CV in the background."""
    background_tasks.add_task(score_unscored_jobs, limit)
    return {"message": f"Matching started for up to {limit} jobs. Check /jobs soon."}


@app.post("/match/sync")
def match_jobs_sync(limit: int = Query(20, description="Max jobs to score")):
    """Score unscored jobs and wait for result (good for testing)."""
    result = score_unscored_jobs(limit=limit)
    return result


@app.post("/jobs/{job_id}/rescore")
def rescore_job(job_id: int, db: Session = Depends(get_db)):
    """Force re-score a single job — useful after updating your CV."""
    try:
        return rescore_job_by_id(job_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── Scraping ──────────────────────────────────────────────────────────────────

@app.post("/scrape", response_model=ScrapeResponse)
def trigger_scrape(
    req: ScrapeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Trigger a scrape immediately. Runs in the background so the request
    returns quickly; use GET /jobs to see results as they come in.
    """
    background_tasks.add_task(_run_scrape, req.keywords, req.location, req.sources, db)

    return ScrapeResponse(
        jobs_found=0,
        jobs_new=0,
        search_id=0,
        message=f"Scraping started for '{req.keywords}' in '{req.location}'. Check /jobs shortly.",
    )


@app.post("/scrape/sync", response_model=ScrapeResponse)
def trigger_scrape_sync(req: ScrapeRequest, db: Session = Depends(get_db)):
    """
    Trigger a scrape and WAIT for it to finish before responding.
    Useful for testing; can take 30–60 seconds.
    """
    jobs_found, jobs_new, search_id = _run_scrape(req.keywords, req.location, req.sources, db)
    return ScrapeResponse(
        jobs_found=jobs_found,
        jobs_new=jobs_new,
        search_id=search_id,
        message=f"Done. Found {jobs_found} jobs, {jobs_new} new.",
    )


def _run_scrape(keywords: str, location: str, sources: list[str], db: Session):
    """Internal: run scrapers and persist results."""
    if sources:
        jobs: list[Job] = run_selected(keywords, location, sources)
    else:
        jobs = run_all(keywords, location)

    new_count = 0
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
            new_count += 1

    search = SearchModel(
        keywords=keywords,
        location=location,
        sources=",".join(sources) if sources else "all",
        jobs_found=len(jobs),
    )
    db.add(search)
    db.commit()
    db.refresh(search)

    return len(jobs), new_count, search.id


# ── Jobs ──────────────────────────────────────────────────────────────────────

@app.get("/jobs", response_model=list[JobOut])
def list_jobs(
    db: Session = Depends(get_db),
    source: Optional[str] = Query(None, description="Filter by source name"),
    min_score: Optional[float] = Query(None, description="Minimum match score (0–10)"),
    saved: Optional[bool] = Query(None),
    applied: Optional[bool] = Query(None),
    dismissed: Optional[bool] = Query(False, description="Include dismissed jobs?"),
    keyword: Optional[str] = Query(None, description="Filter by title keyword"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
):
    """List stored jobs with optional filters. Sorted by match score (best first)."""
    q = db.query(JobModel)

    if source:
        q = q.filter(JobModel.source == source)
    if min_score is not None:
        q = q.filter(JobModel.match_score >= min_score)
    if saved is not None:
        q = q.filter(JobModel.is_saved == saved)
    if applied is not None:
        q = q.filter(JobModel.is_applied == applied)
    if not dismissed:
        q = q.filter(JobModel.is_dismissed == False)
    if keyword:
        q = q.filter(JobModel.title.ilike(f"%{keyword}%"))

    q = q.order_by(
        JobModel.match_score.desc().nulls_last(),
        JobModel.scraped_at.desc()
    )

    return q.offset(offset).limit(limit).all()


@app.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.patch("/jobs/{job_id}", response_model=JobOut)
def update_job(job_id: int, req: JobActionRequest, db: Session = Depends(get_db)):
    """Save, apply, or dismiss a job."""
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if req.is_saved is not None:
        job.is_saved = req.is_saved
    if req.is_applied is not None:
        job.is_applied = req.is_applied
    if req.is_dismissed is not None:
        job.is_dismissed = req.is_dismissed

    db.commit()
    db.refresh(job)
    return job


@app.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    db.delete(job)
    db.commit()


# ── Stats ─────────────────────────────────────────────────────────────────────

@app.get("/stats", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)):
    """Dashboard stats — total jobs, scores, sources breakdown."""
    total   = db.query(func.count(JobModel.id)).scalar()
    scored  = db.query(func.count(JobModel.id)).filter(JobModel.match_score != None).scalar()
    saved   = db.query(func.count(JobModel.id)).filter(JobModel.is_saved == True).scalar()
    applied = db.query(func.count(JobModel.id)).filter(JobModel.is_applied == True).scalar()

    source_rows = (
        db.query(JobModel.source, func.count(JobModel.id))
        .group_by(JobModel.source)
        .all()
    )
    sources = {row[0]: row[1] for row in source_rows}

    return StatsOut(
        total_jobs=total,
        scored_jobs=scored,
        saved_jobs=saved,
        applied_jobs=applied,
        sources=sources,
    )


# ── Search history ────────────────────────────────────────────────────────────

@app.get("/searches")
def list_searches(db: Session = Depends(get_db), limit: int = 20):
    return (
        db.query(SearchModel)
        .order_by(SearchModel.ran_at.desc())
        .limit(limit)
        .all()
    )


# ── CV management ─────────────────────────────────────────────────────────────

@app.get("/cv")
def get_cv_status():
    """Return current CV status — whether one is loaded, char count, preview."""
    return cv_status()


@app.post("/cv/text")
async def upload_cv_text(text: str = Form(...)):
    """Save CV from pasted plain text."""
    try:
        char_count = save_cv_text(text)
        return {"ok": True, "chars": char_count, "message": f"CV saved ({char_count} characters)."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/cv/pdf")
async def upload_cv_pdf(file: UploadFile = File(...)):
    """Upload a PDF CV — text is extracted and saved to cv.txt."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")
    try:
        pdf_bytes = await file.read()
        result = save_cv_from_pdf(pdf_bytes)
        return {
            "ok": True,
            "chars": result["chars"],
            "preview": result["preview"],
            "message": f"PDF parsed and saved ({result['chars']} characters extracted).",
        }
    except ImportError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF extraction failed: {e}")


# ── Scheduler control ─────────────────────────────────────────────────────────

@app.get("/scheduler")
def scheduler_status():
    """Show scheduled jobs and their next run times."""
    from scheduler import create_scheduler
    # Access the running scheduler via APScheduler's global state
    # (the lifespan scheduler is the live one; this gives a read-only view)
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        # Return static config since we can't easily reference the lifespan scheduler
        from scheduler import SCRAPE_KEYWORDS, SCRAPE_LOCATION, SCRAPE_EVERY_HOURS, MATCH_LIMIT, CLEANUP_AFTER_DAYS
        return {
            "status": "running",
            "config": {
                "keywords": SCRAPE_KEYWORDS,
                "location": SCRAPE_LOCATION,
                "scrape_every_hours": SCRAPE_EVERY_HOURS,
                "match_limit": MATCH_LIMIT,
                "cleanup_after_days": CLEANUP_AFTER_DAYS,
            },
            "jobs": ["scrape", "match", "cleanup"],
            "tip": "Edit .env to change schedule config, then restart the server.",
        }
    except Exception as e:
        return {"status": "error", "detail": str(e)}


@app.post("/scheduler/scrape-now")
def scrape_now(background_tasks: BackgroundTasks):
    """Trigger a scrape immediately outside the normal schedule."""
    from scheduler import job_scrape
    background_tasks.add_task(job_scrape)
    return {"message": "Scrape triggered. Check /jobs shortly."}


@app.post("/scheduler/match-now")
def match_now(background_tasks: BackgroundTasks):
    """Trigger AI matching immediately outside the normal schedule."""
    from scheduler import job_match
    background_tasks.add_task(job_match)
    return {"message": "AI matching triggered. Check /jobs shortly."}


@app.post("/scheduler/cleanup-now")
def cleanup_now(background_tasks: BackgroundTasks):
    """Run the cleanup job immediately."""
    from scheduler import job_cleanup
    background_tasks.add_task(job_cleanup)
    return {"message": "Cleanup triggered."}