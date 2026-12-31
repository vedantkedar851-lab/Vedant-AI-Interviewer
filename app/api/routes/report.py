import json
import uuid
from io import BytesIO
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import asc
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from app.models.database import get_db
from app.models.interview import Interview, InterviewTurn
from app.models.report import Resume, EvaluationReport
from app.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/interviews", tags=["report"])


@router.get("/{interview_id}/report")
def get_report(interview_id: str, db: Session = Depends(get_db)):
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    existing = db.query(EvaluationReport).filter(EvaluationReport.interview_id == interview_id).first()
    if existing:
        candidate = interview.candidate
        return {
            "candidate_name": candidate.name,
            "target_role": candidate.target_role,
            "interview_mode": interview.mode,
            "overall_score": existing.overall_score,
            "category_scores": json.loads(existing.category_scores),
            "strengths": json.loads(existing.strengths),
            "weaknesses": json.loads(existing.weaknesses),
            "recommendations": json.loads(existing.recommendations),
            "transcript": [
                {"sequence": t.sequence_number, "question": t.question, "answer": t.answer, "category": t.category}
                for t in db.query(InterviewTurn).filter(
                    InterviewTurn.interview_id == interview_id
                ).order_by(asc(InterviewTurn.sequence_number)).all()
            ],
        }

    resume = db.query(Resume).filter(Resume.candidate_id == interview.candidate_id).order_by(Resume.id.desc()).first()
    profile = json.loads(resume.profile_json) if resume and resume.profile_json else {}
    turns = db.query(InterviewTurn).filter(
        InterviewTurn.interview_id == interview_id
    ).order_by(asc(InterviewTurn.sequence_number)).all()
    transcript = [{"question": t.question, "answer": t.answer or "", "category": t.category} for t in turns]
    evaluation = EvaluationService().evaluate(interview.candidate.target_role, profile, transcript)

    report = EvaluationReport(
        id=str(uuid.uuid4()),
        interview_id=interview_id,
        overall_score=evaluation["overall_score"],
        category_scores=json.dumps(evaluation["category_scores"]),
        strengths=json.dumps(evaluation["strengths"]),
        weaknesses=json.dumps(evaluation["weaknesses"]),
        recommendations=json.dumps(evaluation["recommendations"]),
    )
    db.add(report)
    interview.status = "completed"
    db.commit()
    return {
        "candidate_name": interview.candidate.name,
        "target_role": interview.candidate.target_role,
        "interview_mode": interview.mode,
        "overall_score": evaluation["overall_score"],
        "category_scores": evaluation["category_scores"],
        "strengths": evaluation["strengths"],
        "weaknesses": evaluation["weaknesses"],
        "recommendations": evaluation["recommendations"],
        "transcript": [
            {"sequence": t.sequence_number, "question": t.question, "answer": t.answer, "category": t.category}
            for t in turns
        ],
        "question_feedback": evaluation.get("question_feedback", []),
    }


@router.get("/{interview_id}/report/pdf")
def download_report(interview_id: str, db: Session = Depends(get_db)):
    report = get_report(interview_id, db)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 60

    pdf.setTitle("AI Interviewer Report")
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(50, y, "AI Interviewer Report")
    y -= 40
    pdf.setFont("Helvetica", 11)
    pdf.drawString(50, y, f"Candidate: {report['candidate_name']}")
    y -= 18
    pdf.drawString(50, y, f"Target role: {report['target_role']}")
    y -= 18
    pdf.drawString(50, y, f"Interview mode: {report['interview_mode'].title()}")
    y -= 18
    pdf.drawString(50, y, f"Overall score: {report['overall_score']:.1f}/100")
    y -= 32

    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(50, y, "Performance Breakdown")
    y -= 22
    pdf.setFont("Helvetica", 10)
    for name, category in report["category_scores"].items():
        pdf.drawString(50, y, f"{name}: {category['rating']}/5")
        y -= 16

    for heading, key in (
        ("Strengths", "strengths"),
        ("Areas to Improve", "weaknesses"),
        ("Recommendations", "recommendations"),
    ):
        y -= 12
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(50, y, heading)
        y -= 20
        pdf.setFont("Helvetica", 10)
        for item in report[key]:
            for line in [item[i:i + 85] for i in range(0, len(item), 85)]:
                pdf.drawString(58, y, line)
                y -= 14

    y -= 10
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(50, y, "Interview Transcript")
    y -= 20
    pdf.setFont("Helvetica", 9)
    for turn in report["transcript"]:
        question = f"Q{turn['sequence']}: {turn['question']}"
        answer = f"A: {turn['answer'] or 'No answer'}"
        for line in [question[i:i + 95] for i in range(0, len(question), 95)]:
            pdf.drawString(50, y, line)
            y -= 12
        for line in [answer[i:i + 95] for i in range(0, len(answer), 95)]:
            pdf.drawString(50, y, line)
            y -= 12
        y -= 8
        if y < 60:
            pdf.showPage()
            y = height - 60

    pdf.save()
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=interview-report-{interview_id}.pdf"},
    )
