from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class JobCreate(BaseModel):
    company_name: str
    job_title: str
    job_description: str
    job_link: Optional[str] = None
    status: Optional[str] = "applied"

class JobUpdate(BaseModel):
    status: str

class JobResponse(BaseModel):
    id: int
    company_name: str
    job_title: str
    job_description: str
    job_link: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True