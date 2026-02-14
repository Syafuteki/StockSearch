import os
import requests


class LMStudioClient:
    def __init__(self, base_url: str | None = None, model: str | None = None):
        self.base_url = (base_url or os.getenv("LMSTUDIO_BASE_URL", "http://host.docker.internal:1234")).rstrip("/")
        self.model = model or os.getenv("LMSTUDIO_MODEL", "gpt-oss-20b")

    def chat(self, messages: list[dict], temperature: float = 0.2) -> str:
        url = f"{self.base_url}/v1/chat/completions"
        resp = requests.post(
            url,
            json={
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
            },
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
