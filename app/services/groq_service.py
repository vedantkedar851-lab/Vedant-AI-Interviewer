import json
from groq import Groq
from app.core.config import settings


class GroqService:
    def __init__(self):
        self.client = Groq(api_key=settings.groq_api_key) if settings.groq_api_key else None
        self.model = settings.groq_model

    def _chat(self, system_prompt: str, user_prompt: str) -> str:
        if not self.client:
            raise RuntimeError("Groq API key is not configured")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.25,
        )
        return response.choices[0].message.content or ""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        content = self._chat(system_prompt, user_prompt)
        content = content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        return json.loads(content)

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        return self._chat(system_prompt, user_prompt)
