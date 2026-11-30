import asyncio
import time
from google import genai
from google.genai import types
from google.genai.errors import ServerError
from app.core.config import settings

client = genai.Client(
    api_key=settings.google_api_key,
    http_options=types.HttpOptions(api_version="v1", timeout=20000),  # 20s per call
)

SYSTEM_PROMPT = """You are a trek recommendation assistant.
Answer the user's question using ONLY the trek information provided below.
If the answer isn't in the context, say you don't have enough information.
Do not make up trek details."""

MODELS = ["gemini-3.8-flash", "gemini-2.5-flash"]


def _generate(treks, question: str) -> str:
    context = "\n\n".join(
        f"Trek: {t.name}\nRegion: {t.region}\nDifficulty: {t.difficulty}\n"
        f"Altitude: {t.altitude}m\nDuration: {t.duration_days} days\n"
        f"Season: {t.season}\nDescription: {t.description}"
        for t in treks
    )
    prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {question}"

    last_error = None
    for model in MODELS:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                )
                return response.text
            except ServerError as e:
                last_error = e
                if e.code == 503 and attempt == 0:
                    time.sleep(2)
                    continue
                break  # 503 after retry, or other ServerError — try next model
            # Let all other exceptions (ClientError, network, etc.) propagate up

    # Only reach here if all models returned 503
    return "The AI assistant is experiencing high demand right now. Please try again in a moment."


async def generate_answer(treks, question: str) -> str:
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_generate, treks, question),
            timeout=50.0,
        )
    except asyncio.TimeoutError:
        return "The request timed out. Please try again in a moment."