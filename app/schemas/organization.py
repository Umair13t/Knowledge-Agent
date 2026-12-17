from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(min_length=3, max_length=100)


class OrganizationResponse(BaseModel):
    id: str
    name: str
    slug: str
