from pydantic import BaseModel


class ResumeProfile(BaseModel):
    education: list[str] = []
    technical_skills: list[str] = []
    soft_skills: list[str] = []
    work_experience: list[str] = []
    internship_experience: list[str] = []
    academic_projects: list[str] = []
    certifications: list[str] = []
    achievements: list[str] = []


class ResumeResponse(BaseModel):
    id: str
    filename: str
    parse_status: str
    profile: ResumeProfile | None = None
