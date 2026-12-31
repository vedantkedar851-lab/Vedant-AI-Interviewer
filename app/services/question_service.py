import json
from pathlib import Path
from app.services.groq_service import GroqService

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"


class QuestionService:
    def __init__(self):
        self.groq = GroqService()

    def generate_questions(self, target_role: str, profile: dict) -> list[dict]:
        system_prompt = (PROMPT_DIR / "question_generation.txt").read_text(encoding="utf-8")
        try:
            result = self.groq.generate_json(
                system_prompt,
                json.dumps({"target_role": target_role, "resume_profile": profile}),
            )
            questions = result.get("questions", [])
            if len(questions) >= 6:
                return questions[:8]
        except Exception:
            pass
        return [
            {"question": f"Please introduce yourself and explain your interest in the {target_role} role.", "category": "Introduction"},
            {"question": "Which experience or skill from your resume best prepares you for this role?", "category": "Resume-based"},
            {"question": "Describe a technical skill you have used and explain how you applied it.", "category": "Technical"},
            {"question": "Tell me about a project you completed and your specific contribution.", "category": "Project-based"},
            {"question": "Describe a difficult situation you handled and what you learned.", "category": "Behavioral"},
            {"question": "How would you prioritize tasks when facing a tight deadline?", "category": "Situational"},
        ]
