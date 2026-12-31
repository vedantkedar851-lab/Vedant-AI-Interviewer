import json
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import validate_pdf_filename, validate_upload_header
from app.models.database import get_db
from app.models.candidate import Candidate
from app.models.report import Resume
from app.services.resume_service import ResumeService

router = APIRouter(prefix="/sessions", tags=["resume"])


@router.post("/{session_id}/resume")
async def upload_resume(session_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    candidate = db.get(Candidate, session_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate session not found")
    if not validate_pdf_filename(file.filename or ""):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    content = await file.read()
    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds the {settings.max_upload_size_mb} MB limit.")
    if not validate_upload_header(content):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    resume_id = str(uuid.uuid4())
    file_path = upload_dir / f"{resume_id}.pdf"
    file_path.write_bytes(content)

    resume = Resume(
        id=resume_id,
        candidate_id=session_id,
        filename=file.filename,
        extracted_text="",
        parse_status="processing",
    )
    db.add(resume)
    db.commit()

    try:
        extracted = ResumeService().extract(str(file_path))
        profile = ResumeService().analyze(extracted)
        resume.extracted_text = extracted
        resume.profile_json = json.dumps(profile)
        resume.parse_status = "completed"
        db.commit()
        db.refresh(resume)
        return {"id": resume.id, "filename": resume.filename, "parse_status": resume.parse_status, "profile": profile}
    except ValueError as exc:
        resume.parse_status = "failed"
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        resume.parse_status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Resume processing failed: {type(exc).__name__}")


@router.get("/{session_id}/resume-profile")
def get_resume_profile(session_id: str, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.candidate_id == session_id).order_by(Resume.id.desc()).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    profile = json.loads(resume.profile_json) if resume.profile_json else None
    return {"id": resume.id, "filename": resume.filename, "parse_status": resume.parse_status, "profile": profile}
