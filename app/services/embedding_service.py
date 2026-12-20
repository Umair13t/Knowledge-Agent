from functools import lru_cache

from google import genai
from google.genai import types

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_client():
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def generate_embeddings(
    texts: list[str],
    is_query: bool = False,
) -> list[list[float]]:
    if not texts or any(not text or not text.strip() for text in texts):
        raise ValueError("Texts cannot be empty")

    if len(texts) > 100:
        raise ValueError("Maximum 100 texts per embedding request")

    client = get_embedding_client()
    results = []

    for text in texts:
        if is_query:
            content = f"task: search result | query: {text}"
        else:
            content = f"title: none | text: {text}"

        response = client.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=content,
            config=types.EmbedContentConfig(
                output_dimensionality=settings.EMBEDDING_DIMENSIONS
            ),
        )

        if not response.embeddings or len(response.embeddings) != 1:
            raise ValueError(
                "Gemini returned an invalid number of embeddings " "for a single input"
            )

        embedding = response.embeddings[0].values

        if not embedding or len(embedding) != settings.EMBEDDING_DIMENSIONS:
            raise ValueError("Invalid embedding dimensions returned by Gemini")

        results.append(list(embedding))

    return results


def generate_embedding(text: str, is_query: bool = False) -> list[float]:
    return generate_embeddings([text], is_query=is_query)[0]
