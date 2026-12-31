import json
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import asc
from app.models.database import get_db
from app.models.candidate import Candidate
from app.models.interview import Interview, InterviewTurn
from app.models.report import Resume
from app.schemas.evaluation import StartInterview, AnswerSubmission
from app.services.question_service import QuestionService
from app.services.avatar_service import AvatarService

router = APIRouter(tags=["interview"])


@router.post("/sessions/{session_id}/interview/start")
async def start_interview(session_id: str, payload: StartInterview, db: Session = Depends(get_db)):
    candidate = db.get(Candidate, session_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate session not found")
    mode = payload.mode.lower()
    if mode not in {"text", "video"}:
        raise HTTPException(status_code=400, detail="Mode must be text or video")
    resume = db.query(Resume).filter(Resume.candidate_id == session_id).order_by(Resume.id.desc()).first()
    profile = json.loads(resume.profile_json) if resume and resume.profile_json else {}
    questions = QuestionService().generate_questions(candidate.target_role, profile)

    interview = Interview(
        id=str(uuid.uuid4()),
        candidate_id=session_id,
        mode=mode,
        status="in_progress",
        question_count=len(questions),
        started_at=datetime.utcnow(),
    )
    db.add(interview)
    db.flush()
    for index, item in enumerate(questions, start=1):
        db.add(InterviewTurn(
            interview_id=interview.id,
            question=item["question"],
            category=item.get("category"),
            sequence_number=index,
        ))
    db.commit()

    avatar = await AvatarService().create_session() if mode == "video" else None
    return {
        "interview_id": interview.id,
        "mode": mode,
        "question_count": len(questions),
        "avatar": avatar,
    }


@router.get("/interviews/{interview_id}/next-question")
def next_question(interview_id: str, db: Session = Depends(get_db)):
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    turn = db.query(InterviewTurn).filter(
        InterviewTurn.interview_id == interview_id,
        InterviewTurn.answer.is_(None),
    ).order_by(asc(InterviewTurn.sequence_number)).first()
    if not turn:
        return {"completed": True, "question": None}
    return {
        "completed": False,
        "sequence": turn.sequence_number,
        "question": turn.question,
        "category": turn.category,
        "total": interview.question_count,
    }


@router.post("/interviews/{interview_id}/answers")
def submit_answer(interview_id: str, payload: AnswerSubmission, db: Session = Depends(get_db)):
    if not payload.answer.strip():
        raise HTTPException(status_code=400, detail="Answer cannot be empty")
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    turn = db.query(InterviewTurn).filter(
        InterviewTurn.interview_id == interview_id,
        InterviewTurn.answer.is_(None),
    ).order_by(asc(InterviewTurn.sequence_number)).first()
    if not turn:
        raise HTTPException(status_code=400, detail="No unanswered question remains")
    turn.answer = payload.answer.strip()
    db.commit()
    next_turn = db.query(InterviewTurn).filter(
        InterviewTurn.interview_id == interview_id,
        InterviewTurn.answer.is_(None),
    ).order_by(asc(InterviewTurn.sequence_number)).first()
    return {
        "saved": True,
        "completed": next_turn is None,
        "next_question": None if next_turn is None else {
            "sequence": next_turn.sequence_number,
            "question": next_turn.question,
            "category": next_turn.category,
            "total": interview.question_count,
        },
    }


@router.post("/interviews/{interview_id}/complete")
def complete_interview(interview_id: str, db: Session = Depends(get_db)):
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    interview.status = "completed"
    interview.completed_at = datetime.utcnow()
    db.commit()
    return {"completed": True}


@router.get("/interviews/{interview_id}/transcript")
def get_transcript(interview_id: str, db: Session = Depends(get_db)):
    if not db.get(Interview, interview_id):
        raise HTTPException(status_code=404, detail="Interview not found")
    turns = db.query(InterviewTurn).filter(
        InterviewTurn.interview_id == interview_id
    ).order_by(asc(InterviewTurn.sequence_number)).all()
    return {"turns": [
        {"sequence": t.sequence_number, "question": t.question, "answer": t.answer, "category": t.category}
        for t in turns
    ]}
