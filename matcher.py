"""
AI Matcher — uses Google Gemini (gemini-2.5-pro) to score each job
against your CV and generate tailored application advice.

For each job it returns:
  - match_score  : 0–10 float
  - match_reason : explanation of fit (strengths + gaps)
  - apply_tips   : specific advice on tailoring CV / cover letter
"""

import json
import os
import time
from datetime import datetime

import google.generativeai as genai
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from database import SessionLocal, JobModel
from cv_loader import load_cv

load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = """You are a career coach and expert recruiter.
You receive a candidate's CV and a job listing, and your job is to:
1. Score how well the candidate fits the role (0-10, one decimal place).
2. Explain the fit honestly — strengths and gaps.
3. Give specific, actionable advice on how to tailor the CV and write a cover letter for THIS job.

Be direct, specific, and practical. Do not be generic.
Always respond with valid JSON only — no markdown, no preamble."""

MATCH_PROMPT = """Here is the candidate's CV:

<cv>
{cv}
</cv>

Here is the job listing:

<job>
Title: {title}
Company: {company}
Location: {location}
Type: {job_type}
Salary: {salary}
Description:
{description}
</job>

Respond ONLY with a JSON object in this exact shape:
{{
  "match_score": <float 0-10>,
  "match_reason": "<one paragraph: what makes this a good or poor fit, mention specific skills/experience>",
  "apply_tips": [
    "<specific tip 1: e.g. Highlight your X experience in the first bullet of your summary>",
    "<specific tip 2>",
    "<specific tip 3>"
  ]
}}"""


def _get_model():
    return genai.GenerativeModel(
        model_name=MODEL,
        system_instruction=SYSTEM_PROMPT,
        generation_config=genai.GenerationConfig(
            temperature=0.2,
            max_output_tokens=1024,
        ),
    )


def _parse_response(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1].lstrip("json").strip()
    return json.loads(raw)


def score_job(job: JobModel, cv_text: str) -> dict:
    """Call Gemini API to score a single job. Returns parsed dict."""
    prompt = MATCH_PROMPT.format(
        cv=cv_text,
        title=job.title,
        company=job.company or "Unknown company",
        location=job.location or "Not specified",
        job_type=job.job_type or "Not specified",
        salary=job.salary or "Not specified",
        description=(job.description or "No description available.")[:3000],
    )
    response = _get_model().generate_content(prompt)
    return _parse_response(response.text)


def _save_score(db: Session, job: JobModel, result: dict):
    job.match_score = float(result["match_score"])
    tips = result.get("apply_tips", [])
    tips_text = "\n".join(f"• {t}" for t in tips) if tips else ""
    reason = result.get("match_reason", "")
    job.match_reason = f"{reason}\n\nAPPLICATION TIPS:\n{tips_text}" if tips_text else reason
    job.scored_at = datetime.utcnow()
    db.commit()


def score_unscored_jobs(limit: int = 50, delay_between: float = 0.5) -> dict:
    db: Session = SessionLocal()
    cv_text = load_cv()

    try:
        jobs = (
            db.query(JobModel)
            .filter(JobModel.match_score == None)
            .filter(JobModel.is_dismissed == False)
            .order_by(JobModel.scraped_at.desc())
            .limit(limit)
            .all()
        )

        if not jobs:
            return {"scored": 0, "errors": 0, "message": "No unscored jobs found."}

        print(f"[Matcher] Scoring {len(jobs)} jobs with Gemini ({MODEL})...")
        scored = errors = 0

        for job in jobs:
            try:
                result = score_job(job, cv_text)
                _save_score(db, job, result)
                scored += 1
                print(f"  [{scored}/{len(jobs)}] {job.title} @ {job.company or '?'} → {job.match_score}/10")
                time.sleep(delay_between)
            except json.JSONDecodeError as e:
                print(f"  [!] JSON parse error for job {job.id}: {e}")
                errors += 1
            except Exception as e:
                print(f"  [!] Error for job {job.id}: {type(e).__name__}: {e}")
                errors += 1
                time.sleep(5)

        return {"scored": scored, "errors": errors, "message": f"Done. Scored {scored} jobs."}
    finally:
        db.close()


def rescore_job_by_id(job_id: int) -> dict:
    db: Session = SessionLocal()
    cv_text = load_cv()

    try:
        job = db.query(JobModel).filter(JobModel.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found.")
        result = score_job(job, cv_text)
        _save_score(db, job, result)
        return {"job_id": job_id, "match_score": job.match_score, "match_reason": job.match_reason}
    finally:
        db.close()