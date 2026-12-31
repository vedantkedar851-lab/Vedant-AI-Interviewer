import json
from pathlib import Path
from app.services.groq_service import GroqService
from app.services.pdf_service import extract_pdf_text
from app.schemas.resume import ResumeProfile


PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"


def local_resume_profile(text: str) -> dict:
    words = [word.strip(".,;:()[]{}") for word in text.split()]
    technical = sorted({
        word for word in words
        if word.lower() in {
            "python", "javascript", "java", "c++", "sql", "react", "node.js",
            "fastapi", "django", "aws", "docker", "git", "typescript", "html",
            "css", "machine learning", "data", "api",
        }
    })
    return {
        "education": [],
        "technical_skills": technical,
        "soft_skills": [],
        "work_experience": [],
        "internship_experience": [],
        "academic_projects": [],
        "certifications": [],
        "achievements": [],
    }


class ResumeService:
    def __init__(self):
        self.groq = GroqService()

    def extract(self, file_path: str) -> str:
        return extract_pdf_text(file_path)

    def analyze(self, resume_text: str) -> dict:
        system_prompt = (PROMPT_DIR / "resume_analysis.txt").read_text(encoding="utf-8")
        try:
            return self.groq.generate_json(system_prompt, resume_text[:12000])
        except Exception:
            return local_resume_profile(resume_text)
