import asyncio

from fastapi import APIRouter, File, HTTPException, UploadFile
from groq import Groq

from app.core.config import settings

router = APIRouter(prefix="/speech", tags=["speech"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024
SUPPORTED_AUDIO_TYPES = {
    "audio/mp4",
    "audio/mpeg",
    "audio/ogg",
    "audio/wav",
    "audio/webm",
    "audio/x-m4a",
    "audio/x-wav",
}


def _transcribe_audio(filename: str, content: bytes, content_type: str) -> str:
    client = Groq(api_key=settings.groq_api_key)
    result = client.audio.transcriptions.create(
        file=(filename, content, content_type),
        model="whisper-large-v3-turbo",
        response_format="json",
    )
    text = result.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="No speech was detected. Try again or type your answer.")
    return text


@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    if not settings.groq_api_key:
        raise HTTPException(status_code=503, detail="Voice transcription is not configured. Type your answer instead.")

    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in SUPPORTED_AUDIO_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported audio format. Record your answer again.")

    content = await file.read(MAX_AUDIO_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The voice recording is empty. Try recording again.")
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="The recording is too large. Keep voice answers under one minute.")

    filename = file.filename or "answer.webm"
    try:
        text = await asyncio.to_thread(_transcribe_audio, filename, content, content_type)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Voice transcription failed ({type(exc).__name__}). Check the AI service configuration or type your answer.",
        ) from exc
    return {"text": text}
