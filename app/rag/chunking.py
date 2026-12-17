import re


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid overlap value")

    if not text or not text.strip():
        return []

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    paragraphs = re.split(r"\n\s*\n", text)

    paragraphs = [re.sub(r"[ \t]+", " ", p).strip() for p in paragraphs if p.strip()]

    normalized_text = "\n\n".join(paragraphs)

    chunks = []
    start = 0

    while start < len(normalized_text):

        end = min(start + chunk_size, len(normalized_text))

        if end < len(normalized_text):

            search_start = start + int(chunk_size * 0.6)

            boundary = normalized_text.rfind("\n\n", search_start, end)

            if boundary == -1:
                boundary = normalized_text.rfind(" ", search_start, end)

            if boundary > start:
                end = boundary

        chunk = normalized_text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(normalized_text):
            break

        start = max(end - overlap, start + 1)

    return chunks
