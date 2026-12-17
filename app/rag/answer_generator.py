from uuid import UUID

from sqlalchemy.orm import Session

from app.rag.retriever import retrieve_relevant_chunks
from app.services.llm_service import generate_answer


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
        return {
            "answer": (
                "I could not find this information "
                "in the available company documents."
            ),
            "citations": [],
        }

    context_parts = []
    citations = []

    for index, chunk in enumerate(chunks, start=1):
        source_label = f"S{index}"

        context_parts.append(f"""
[{source_label}]
Filename: {chunk['filename']}
Document ID: {chunk['document_id']}
Chunk Index: {chunk['chunk_index']}
Content:
{chunk['content']}
""")

        citations.append(
            {
                "document_id": chunk["document_id"],
                "filename": chunk["filename"],
                "chunk_index": chunk["chunk_index"],
                "similarity": chunk["similarity"],
            }
        )

    context = "\n\n".join(context_parts)

    answer = generate_answer(
        question=question,
        context=context,
    )

    if answer.strip() == (
        "I could not find this information " "in the available company documents."
    ):
        citations = []

    return {
        "answer": answer,
        "citations": citations,
    }
