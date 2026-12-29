from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class TranslationRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="English text submitted for translation into Nigerian Sign Language.",
    )


class SignUnit(BaseModel):
    phrase: str
    animation_id: Optional[str] = None
    duration: Optional[float] = None
    label: Optional[str] = None
    sign_id: Optional[str] = None
    recording_id: Optional[str] = None
    animation_endpoint: Optional[str] = None
    quality_status: Optional[str] = None
    linguistic_validation_status: Optional[str] = None
    message: Optional[str] = None


class TranslationResponse(BaseModel):
    original_text: str
    normalized_text: str
    translated_text: Optional[str] = None
    sign_units: list[SignUnit] = Field(default_factory=list)
    confidence: Optional[float] = None
    status: str
    message: str


class RecordingSummary(BaseModel):
    recording_id: str
    file_path: Optional[str] = None
    frames: int = 0
    duration_ms: float = 0.0
    quality_status: str = "unknown"
    linguistic_validation_status: str = "unreviewed"
    sign_id: Optional[str] = None
    usable: bool = False
    quality_score: float = 0.0
    hand_union_coverage: float = 0.0
    right_hand_coverage: float = 0.0
    left_hand_coverage: float = 0.0
    both_hands_coverage: float = 0.0
    face_coverage: float = 0.0
    pose_coverage: float = 0.0
    ambiguous_frame_rate: float = 0.0
    issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SignSummary(BaseModel):
    label: str
    phrase: str
    aliases: list[str] = Field(default_factory=list)
    sign_id: Optional[str] = None
    language: str = "Nigerian Sign Language"
    recording_count: int = 0
    usable_recording_count: int = 0
    supported: bool = False
    best_recording: Optional[RecordingSummary] = None
    linguistic_validation_status: str = "unreviewed"
    limitation: Optional[str] = None


class AnimationInfo(RecordingSummary):
    signer_id: Optional[str] = None
    category: Optional[str] = None
    repetition: Optional[int] = None
    recording_type: Optional[str] = None
    recorded_at: Optional[str] = None
    recording_fps: Optional[float] = None
    right_detection_rate: Optional[float] = None
    left_detection_rate: Optional[float] = None
    face_detection_rate: Optional[float] = None
    pose_detection_rate: Optional[float] = None
    selection_reason: Optional[str] = None
    available_recordings: list[dict[str, Any]] = Field(default_factory=list)


class AnimationResponse(BaseModel):
    label: str
    sign_id: Optional[str] = None
    recording_id: str
    frame_count: int
    timestamps: list[int]
    duration_ms: float
    hands: list[Any]
    face: list[Any]
    blendshapes: list[Any]
    pose: list[Any]
    recording_info: AnimationInfo


class TranscriptSegmentModel(BaseModel):
    start: Optional[float] = None
    end: Optional[float] = None
    text: str
    confidence: Optional[float] = None


class TranscriptionResponse(BaseModel):
    text: str
    language: Optional[str] = None
    segments: list[TranscriptSegmentModel] = Field(default_factory=list)
    provider: str
    model: Optional[str] = None
    duration_seconds: Optional[float] = None
    warnings: list[str] = Field(default_factory=list)


class ContextInterpretationModel(BaseModel):
    original_text: str
    normalized_text: str
    detected_language: Optional[str] = None
    speaker_intent: str
    meaning_summary: str
    entities: list[str] = Field(default_factory=list)
    time_references: list[str] = Field(default_factory=list)
    negation: bool = False
    question: bool = False
    command: bool = False
    conditional: bool = False
    idioms: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    source: str
    notes: list[str] = Field(default_factory=list)


class SpeechTranslationResponse(BaseModel):
    transcription: TranscriptionResponse
    interpretation: ContextInterpretationModel
    translation: TranslationResponse
