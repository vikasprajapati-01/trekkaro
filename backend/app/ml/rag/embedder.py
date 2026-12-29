import math
from google import genai
from google.genai import types
from app.core.config import settings

client = genai.Client(
    api_key=settings.google_api_key,
    http_options=types.HttpOptions(api_version="v1", timeout=9000, retry_options=types.HttpRetryOptions(attempts=1)),
)

def valid_vector(values):
    return values is not None and len(values) == 768 and all(math.isfinite(x) for x in values) and any(values)


def embed_text(text: str) -> list[float]:
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=768,
        ),
    )
    return response.embeddings[0].values

def embed_query(text: str) -> list[float]:
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=768,
        ),
    )
    return response.embeddings[0].values

def build_trek_content(trek) -> str:
    parts = [
        trek.name,
        trek.region or "",
        trek.difficulty or "",
        f"{trek.altitude}m" if trek.altitude else "",
        f"{trek.duration_days} days" if trek.duration_days else "",
        trek.season or "",
        trek.description or "",
        " ".join(trek.tags.split(",")) if trek.tags else "",  # tags is a comma-separated string
    ]
    return " | ".join(p for p in parts if p)
