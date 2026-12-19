
from pydantic import BaseModel, Field
from typing import Optional


class TranslationRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        description="English text submitted for translation into Nigerian Sign Language."
    )


class SignUnit(BaseModel):
    phrase: str
    animation_id: Optional[str] = None
    duration: Optional[float] = None


class TranslationResponse(BaseModel):
    original_text: str
    translated_text: Optional[str] = None
    sign_units: list[SignUnit] = Field(default_factory=list)
    confidence: Optional[float] = None
    status: str
    message: str
