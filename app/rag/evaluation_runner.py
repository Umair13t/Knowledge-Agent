from uuid import UUID

from sqlalchemy.orm import Session

from app.rag.evaluation_dataset import EVALUATION_DATASET
from app.rag.retriever import retrieve_relevant_chunks
from app.rag.evaluation import evaluate_retrieval


def run_retrieval_evaluation(
    db: Session,
    organization_id: UUID,
    top_k: int = 5,
) -> dict:

    results = []

    for test_case in EVALUATION_DATASET:
        retrieved_chunks = retrieve_relevant_chunks(
            db=db,
            organization_id=organization_id,
            query=test_case["query"],
            top_k=top_k,
        )

        retrieved_ids = [chunk["chunk_id"] for chunk in retrieved_chunks]

        metrics = evaluate_retrieval(
            retrieved_ids=retrieved_ids,
            relevant_ids=test_case["relevant_chunk_ids"],
            k=top_k,
        )

        results.append(
            {
                "query": test_case["query"],
                "retrieved_count": len(retrieved_ids),
                "metrics": metrics,
            }
        )

    total = len(results)
    if total == 0:
        return {
            "total_queries": 0,
            "average_precision_at_k": 0.0,
            "average_recall_at_k": 0.0,
            "mean_reciprocal_rank": 0.0,
            "results": [],
        }

    return {
        "total_queries": total,
        "average_precision_at_k": round(
            sum(r["metrics"]["precision_at_k"] for r in results) / total,
            4,
        ),
        "average_recall_at_k": round(
            sum(r["metrics"]["recall_at_k"] for r in results) / total,
            4,
        ),
        "mean_reciprocal_rank": round(
            sum(r["metrics"]["reciprocal_rank"] for r in results) / total,
            4,
        ),
        "results": results,
    }
