from pydantic import BaseModel


class StartInterview(BaseModel):
    mode: str


class AnswerSubmission(BaseModel):
    answer: str


class CategoryScore(BaseModel):
    rating: int
    score: float
    weight: int


class EvaluationResponse(BaseModel):
    id: str
    overall_score: float
    category_scores: dict[str, CategoryScore]
    strengths: list[str]
    weaknesses: list[str]
    recommendations: list[str]
