from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.models.database import Base, engine
from app.models.candidate import Candidate
from app.models.interview import Interview, InterviewTurn
from app.models.report import Resume, EvaluationReport
from app.models.account import Account
from app.api.routes.candidate import router as candidate_router
from app.api.routes.resume import router as resume_router
from app.api.routes.interview import router as interview_router
from app.api.routes.report import router as report_router
from app.api.routes.auth import router as auth_router, is_authenticated, DEMO_COOKIE
from app.api.routes.speech import router as speech_router

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="AI Interviewer",
    description="Resume-aware text and video interview practice platform",
    version="1.0",
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

app.include_router(candidate_router, prefix="/api/v1")
app.include_router(resume_router, prefix="/api/v1")
app.include_router(interview_router, prefix="/api/v1")
app.include_router(report_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(speech_router, prefix="/api/v1")

Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "landing.html")


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse(request, "index.html")


@app.get("/login", response_class=HTMLResponse)
def login(request: Request):
    if is_authenticated(request):
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html")


@app.get("/signup", response_class=HTMLResponse)
def signup(request: Request):
    if is_authenticated(request):
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse(request, "signup.html")


@app.get("/demo")
def demo():
    response = RedirectResponse(url="/dashboard", status_code=302)
    response.set_cookie(DEMO_COOKIE, "1", max_age=60 * 60 * 24, httponly=True, samesite="lax")
    return response


@app.get("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("ai_interviewer_session", httponly=True, samesite="lax")
    response.delete_cookie(DEMO_COOKIE, httponly=True, samesite="lax")
    return response


@app.get("/health")
def health():
    return {"status": "ok"}
