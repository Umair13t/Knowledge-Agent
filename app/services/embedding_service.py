from functools import lru_cache

from google import genai
from google.genai import types

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_client():
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def generate_embedding(text: str, is_query: bool = False) -> list[float]:
    if not text or not text.strip():
        raise ValueError("Text cannot be empty")

    client = get_embedding_client()

    if is_query:
        formatted_text = f"task: search result | query: {text}"
    else:
        formatted_text = f"title: none | text: {text}"

    response = client.models.embed_content(
        model=settings.EMBEDDING_MODEL,
        contents=formatted_text,
        config=types.EmbedContentConfig(
            output_dimensionality=settings.EMBEDDING_DIMENSIONS
        ),
    )

    if not response.embeddings:
        raise ValueError("Gemini returned no embeddings")

    embedding = response.embeddings[0].values

    if not embedding:
        raise ValueError("Empty embedding returned by Gemini")

    if len(embedding) != settings.EMBEDDING_DIMENSIONS:
        raise ValueError(
            f"Expected {settings.EMBEDDING_DIMENSIONS} dimensions, "
            f"got {len(embedding)}"
        )

    return list(embedding)
