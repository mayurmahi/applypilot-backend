from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine
from app.models import user, job, resume
from app.routers import auth, jobs, resume as resume_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="ApplyPilot")
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://applypilot-frontend-blue.vercel.app"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(resume_router.router)

@app.get("/")
def root():
    return {"message": "ApplyPilot API is running!"}