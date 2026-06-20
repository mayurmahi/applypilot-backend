from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import ResumeResponse, UpdateTailoredResume
from app.utils.auth import get_current_user
from app.services.file_parser import extract_text_from_pdf, extract_text_from_docx, chunk_text, generate_pdf_from_json
from app.services.vector_store import add_resume_chunks, delete_user_chunks
from typing import List
from app.models.job import Job
from app.models.resume import TailoredResume
from app.schemas.resume import TailoredResumeResponse
from app.agents.resume_agent import resume_workflow
import json

router = APIRouter(prefix="/resume", tags=["Resume"])

@router.post("/upload", response_model=ResumeResponse)
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_bytes = await file.read()

    if file.filename.endswith(".pdf"):
        text = extract_text_from_pdf(file_bytes)
    elif file.filename.endswith(".docx"):
        text = extract_text_from_docx(file_bytes)
    else:
        raise HTTPException(status_code=400, detail="Only PDF or DOCX files are supported")

    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from file")

    existing = db.query(Resume).filter(Resume.user_id == current_user.id).first()
    if existing:
        db.delete(existing)
        db.commit()
        delete_user_chunks(current_user.id)

    new_resume = Resume(user_id=current_user.id, raw_text=text)
    db.add(new_resume)
    db.commit()
    db.refresh(new_resume)

    chunks = chunk_text(text)
    add_resume_chunks(current_user.id, chunks)

    return new_resume

@router.get("/me", response_model=ResumeResponse)
def get_my_resume(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    resume = db.query(Resume).filter(Resume.user_id == current_user.id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="No resume uploaded yet")
    return resume


@router.post("/tailor/{job_id}")
def tailor_resume(job_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    resume = db.query(Resume).filter(Resume.user_id == current_user.id).first()
    if not resume:
        raise HTTPException(status_code=400, detail="Please upload your resume first")

    initial_state = {
        "user_id": current_user.id,
        "job_description": job.job_description,
        "full_resume_text": resume.raw_text,
        "parsed_skills": [],
        "relevant_chunks": [],
        "tailored_content": "",
        "match_score": 0,
        "missing_keywords": []
    }

    result = resume_workflow.invoke(initial_state)

    tailored = TailoredResume(
        user_id=current_user.id,
        job_id=job_id,
        tailored_content=result["tailored_content"], # DB expects string (JSON string)
        match_score=result["match_score"],
        missing_keywords=", ".join(result["missing_keywords"])
    )
    db.add(tailored)
    db.commit()
    db.refresh(tailored)

    # Return as dict for frontend to parse easily
    return {
        "id": tailored.id,
        "job_id": tailored.job_id,
        "tailored_content": json.loads(tailored.tailored_content),
        "match_score": tailored.match_score,
        "missing_keywords": tailored.missing_keywords,
        "created_at": tailored.created_at
    }


@router.get("/tailored/{job_id}")
def get_tailored_versions(job_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    results = db.query(TailoredResume).filter(
        TailoredResume.job_id == job_id,
        TailoredResume.user_id == current_user.id
    ).order_by(TailoredResume.created_at.desc()).all()
    
    response_data = []
    for item in results:
        # Try-Except block purane plain-text data ko handle karne ke liye
        try:
            content_json = json.loads(item.tailored_content)
        except (json.JSONDecodeError, TypeError):
            # Agar purana data plain text hai, toh usse ek default JSON structure mein wrap kar do
            content_json = {
                "name": "Old Version (Plain Text)",
                "contact": "",
                "summary": item.tailored_content,  # Poora plain text summary mein daal diya
                "skills": [],
                "experience": [],
                "projects": [],
                "education": []
            }

        response_data.append({
            "id": item.id,
            "job_id": item.job_id,
            "tailored_content": content_json,
            "match_score": item.match_score,
            "missing_keywords": item.missing_keywords,
            "created_at": item.created_at
        })
    return response_data

# NAYA ENDPOINT: Frontend se JSON data update/edit karne ke liye
@router.put("/tailored/{tailored_id}")
def update_tailored_resume(tailored_id: int, data: UpdateTailoredResume, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tailored = db.query(TailoredResume).filter(TailoredResume.id == tailored_id, TailoredResume.user_id == current_user.id).first()
    if not tailored:
        raise HTTPException(status_code=404, detail="Tailored resume not found")

    # Save edited dict back as string to DB
    tailored.tailored_content = json.dumps(data.tailored_content)
    db.commit()
    db.refresh(tailored)
    return {"message": "Resume updated successfully"}


# NAYA ENDPOINT: PDF Download karne ke liye
@router.get("/tailored/{tailored_id}/download")
def download_tailored_pdf(tailored_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tailored = db.query(TailoredResume).filter(TailoredResume.id == tailored_id, TailoredResume.user_id == current_user.id).first()
    if not tailored:
        raise HTTPException(status_code=404, detail="Tailored resume not found")

    try:
        resume_data = json.loads(tailored.tailored_content)
    except:
        raise HTTPException(status_code=500, detail="Stored resume format is not valid JSON")

    pdf_bytes = generate_pdf_from_json(resume_data)

    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=Tailored_Resume_{tailored_id}.pdf"})