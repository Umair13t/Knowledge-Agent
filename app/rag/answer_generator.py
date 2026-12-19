import re
from uuid import UUID

from sqlalchemy.orm import Session

from app.rag.retriever import retrieve_relevant_chunks
from app.services.llm_service import generate_answer

NO_ANSWER = "I could not find this information " "in the available company documents."

CITATION_PATTERN = re.compile(r"\[S(\d+)\]")


def generate_rag_answer(
    db: Session,
    organization_id: UUID,
    question: str,
    top_k: int = 5,
) -> dict:

    chunks = retrieve_relevant_chunks(
        db=db,
        organization_id=organization_id,
        query=question,
        top_k=top_k,
        min_similarity=0.30,
    )

    if not chunks:
        return {"answer": NO_ANSWER, "citations": []}

    context_parts = []
    source_map = {}

    for index, chunk in enumerate(chunks, start=1):
        label = f"S{index}"
        source_map[label] = {
            "source_label": label,
            "document_id": chunk["document_id"],
            "filename": chunk["filename"],
            "chunk_index": chunk["chunk_index"],
            "similarity": chunk["similarity"],
        }

        context_parts.append(
            f"[{label}]\n"
            f"Filename: {chunk['filename']}\n"
            f"Content:\n{chunk['content']}"
        )

    context = "\n\n".join(context_parts)

    answer = generate_answer(
        question=question,
        context=context,
    ).strip()

    if answer == NO_ANSWER:
        return {"answer": NO_ANSWER, "citations": []}

    mentioned_labels = set(CITATION_PATTERN.findall(answer))
    valid_labels = {label for label in mentioned_labels if f"S{label}" in source_map}

    # Reject answers without at least one valid source citation.
    if not valid_labels:
        return {"answer": NO_ANSWER, "citations": []}

    # Remove fabricated or invalid source references.
    answer = CITATION_PATTERN.sub(
        lambda match: match.group(0) if f"S{match.group(1)}" in source_map else "",
        answer,
    )

    citations = [
        source_map[f"S{index}"]
        for index in sorted((int(label) for label in valid_labels))
    ]

    return {
        "answer": answer.strip(),
        "citations": citations,
    }
