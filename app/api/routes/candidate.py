import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.database import get_db
from app.models.candidate import Candidate
from app.schemas.candidate import CandidateCreate

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("")
def create_session(payload: CandidateCreate, db: Session = Depends(get_db)):
    candidate = Candidate(id=str(uuid.uuid4()), name=payload.name.strip(), target_role=payload.target_role.strip())
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return {"id": candidate.id, "name": candidate.name, "target_role": candidate.target_role}


@router.get("/{session_id}")
def get_session(session_id: str, db: Session = Depends(get_db)):
    candidate = db.get(Candidate, session_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate session not found")
    return {
        "id": candidate.id,
        "name": candidate.name,
        "target_role": candidate.target_role,
        "resumes": [{"id": r.id, "filename": r.filename, "parse_status": r.parse_status} for r in candidate.resumes],
        "interviews": [{"id": i.id, "mode": i.mode, "status": i.status} for i in candidate.interviews],
    }


@router.delete("/{session_id}")
def delete_session(session_id: str, db: Session = Depends(get_db)):
    candidate = db.get(Candidate, session_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate session not found")
    db.delete(candidate)
    db.commit()
    return {"deleted": True}
