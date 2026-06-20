from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict, Any

class ResumeResponse(BaseModel):
    id: int
    raw_text: str
    created_at: datetime

    class Config:
        from_attributes = True

# Naya schema update karne ke liye
class UpdateTailoredResume(BaseModel):
    tailored_content: Dict[str, Any]  # Frontend yahan edited JSON bheja karega

class TailoredResumeResponse(BaseModel):
    id: int
    job_id: int
    # Return karte time DB string ko dictionary (JSON object) bana ke bhejenge
    tailored_content: Dict[str, Any] 
    match_score: Optional[int]
    missing_keywords: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True