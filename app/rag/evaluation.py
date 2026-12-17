def precision_at_k(
    retrieved_ids: list[str],
    relevant_ids: set[str],
    k: int,
) -> float:
    if k < 1:
        raise ValueError("k must be at least 1")

    retrieved = retrieved_ids[:k]

    if not retrieved:
        return 0.0

    relevant_count = sum(1 for chunk_id in retrieved if chunk_id in relevant_ids)

    return relevant_count / len(retrieved)


def recall_at_k(
    retrieved_ids: list[str],
    relevant_ids: set[str],
    k: int,
) -> float:
    if k < 1:
        raise ValueError("k must be at least 1")

    if not relevant_ids:
        return 0.0

    retrieved = set(retrieved_ids[:k])
    relevant_retrieved = retrieved.intersection(relevant_ids)

    return len(relevant_retrieved) / len(relevant_ids)


def reciprocal_rank(
    retrieved_ids: list[str],
    relevant_ids: set[str],
) -> float:
    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            return 1 / rank

    return 0.0


def mean_reciprocal_rank(
    queries: list[dict],
) -> float:
    if not queries:
        return 0.0

    scores = [
        reciprocal_rank(
            query["retrieved_ids"],
            set(query["relevant_ids"]),
        )
        for query in queries
    ]

    return sum(scores) / len(scores)


def evaluate_retrieval(
    retrieved_ids: list[str],
    relevant_ids: set[str],
    k: int = 5,
) -> dict:
    return {
        "precision_at_k": round(precision_at_k(retrieved_ids, relevant_ids, k), 4),
        "recall_at_k": round(recall_at_k(retrieved_ids, relevant_ids, k), 4),
        "reciprocal_rank": round(reciprocal_rank(retrieved_ids, relevant_ids), 4),
    }
