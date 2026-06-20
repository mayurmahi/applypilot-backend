from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    # DB Level Cascade: ondelete="CASCADE"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    company_name = Column(String, nullable=False)
    job_title = Column(String, nullable=False)
    job_description = Column(Text, nullable=False)
    job_link = Column(String, nullable=True)
    status = Column(String, default="applied")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="jobs")
    # Job delete hote hi uski tailored history automatically delete ho jayegi
    tailored_resumes = relationship("TailoredResume", back_populates="job", cascade="all, delete-orphan")