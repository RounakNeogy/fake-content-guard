from typing import List, Optional
from pydantic import BaseModel, Field


class AnalyzeUrlRequest(BaseModel):
    media_url: str = Field(..., description="URL of image or video")
    source_url: Optional[str] = Field(None, description="Page URL where content was found")
    claimed_caption: Optional[str] = Field(None, description="Optional user supplied claim text")


class DetectorSignal(BaseModel):
    detector: str
    family: str
    score: float = Field(..., ge=0.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    rationale: str


class AnalyzeResponse(BaseModel):
    final_score: float = Field(..., ge=0.0, le=1.0)
    risk_level: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    verdict: str
    signals: List[DetectorSignal]
    recommendations: List[str]
