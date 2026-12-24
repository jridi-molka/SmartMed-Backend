from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v or None  # un commentaire vide devient None


class ReviewOut(BaseModel):
    id: int
    doctor_id: int
    appointment_id: int
    patient_name: str
    rating: int
    comment: str | None
    sentiment: str | None = None
    themes: list[str] | None = None
    created_at: datetime


class ReviewListOut(BaseModel):
    items: list[ReviewOut]
    total: int