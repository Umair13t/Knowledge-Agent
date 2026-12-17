from app.services.embedding_service import generate_embedding

text = "Employees receive 20 annual leaves."

vector = generate_embedding(text)

print("Embedding dimensions:", len(vector))
print("First 5 values:", vector[:5])

query_vector = generate_embedding(
    "How many annual leaves do employees receive?",
    is_query=True,
)

print("Query dimensions:", len(query_vector))
