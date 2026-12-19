from pydantic import BaseModel, Field


class ChatSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    content: str
    similarity: float


class ChatSearchResponse(BaseModel):
    query: str
    results: list[RetrievedChunk]


class ChatAskRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class Citation(BaseModel):
    document_id: str
    filename: str
    chunk_index: int
    similarity: float
    source_label: str


class ChatAskResponse(BaseModel):
    query: str
    answer: str
    citations: list[Citation]
