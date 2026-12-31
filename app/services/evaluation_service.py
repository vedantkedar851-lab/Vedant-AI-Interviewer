import json
from pathlib import Path
from app.services.groq_service import GroqService

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"

WEIGHTS = {
    "Role Knowledge": 25,
    "Answer Relevance": 20,
    "Communication": 15,
    "Problem Solving": 20,
    "Resume and Project Knowledge": 20,
}


def calculate_overall(category_scores: dict[str, dict]) -> float:
    total = sum(category["rating"] / 5 * weight for (name, weight) in WEIGHTS.items()
                for category in [category_scores.get(name, {"rating": 0})])
    return round(total, 1)


class EvaluationService:
    def __init__(self):
        self.groq = GroqService()

    def evaluate(self, target_role: str, resume_profile: dict, transcript: list[dict]) -> dict:
        system_prompt = (PROMPT_DIR / "evaluation.txt").read_text(encoding="utf-8")
        payload = json.dumps({
            "target_role": target_role,
            "resume_profile": resume_profile,
            "transcript": transcript,
        })
        try:
            result = self.groq.generate_json(system_prompt, payload)
            ratings = result["category_ratings"]
            category_scores = {
                name: {
                    "rating": max(0, min(5, int(ratings.get(name, {"rating": 3}).get("rating", 3))))
                    if isinstance(ratings.get(name), dict)
                    else max(0, min(5, int(ratings.get(name, 3)))),
                    "weight": weight,
                    "score": 0,
                }
                for name, weight in WEIGHTS.items()
            }
            for name, category in category_scores.items():
                category["score"] = round(category["rating"] / 5 * category["weight"], 1)
            return {
                "category_scores": category_scores,
                "overall_score": calculate_overall(category_scores),
                "strengths": result.get("strengths", []),
                "weaknesses": result.get("weaknesses", []),
                "recommendations": result.get("recommendations", []),
                "question_feedback": result.get("question_feedback", []),
            }
        except Exception:
            answered = sum(bool(turn.get("answer", "").strip()) for turn in transcript)
            default_rating = 3 if answered else 0
            category_scores = {
                name: {
                    "rating": default_rating,
                    "weight": weight,
                    "score": round(default_rating / 5 * weight, 1),
                }
                for name, weight in WEIGHTS.items()
            }
            return {
                "category_scores": category_scores,
                "overall_score": calculate_overall(category_scores),
                "strengths": ["Completed the interview"] if answered else [],
                "weaknesses": ["Add more specific, measurable examples"] if answered else ["No answers were submitted"],
                "recommendations": ["Practice concise, structured answers using relevant resume examples"],
                "question_feedback": [],
            }
