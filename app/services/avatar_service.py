import httpx
from app.core.config import settings


class AvatarService:
    async def create_session(self) -> dict:
        if not settings.beyond_presence_api_key:
            return {"configured": False, "fallback": "text", "message": "Video provider is not configured. Text fallback is active."}

        if not settings.beyond_presence_avatar_id:
            return {"configured": False, "fallback": "text", "message": "Beyond Presence avatar ID is not configured."}

        headers = {"Authorization": f"Bearer {settings.beyond_presence_api_key}"}
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    "https://api.bey.dev/v1/sessions",
                    headers=headers,
                    json={"avatar_id": settings.beyond_presence_avatar_id},
                )
            response.raise_for_status()
            return {"configured": True, "fallback": "none", **response.json()}
        except Exception as exc:
            return {
                "configured": False,
                "fallback": "text",
                "message": f"Avatar provider unavailable: {type(exc).__name__}",
            }
