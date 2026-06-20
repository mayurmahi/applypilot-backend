from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from app.config import settings
from app.services.vector_store import search_resume_chunks
import json

llm = ChatGroq(
    api_key=settings.GROQ_API_KEY,
    model="llama-3.3-70b-versatile",
    temperature=0.3
)

class AgentState(TypedDict):
    user_id: int
    job_description: str
    full_resume_text: str
    parsed_skills: List[str]
    relevant_chunks: List[str]
    tailored_content: str  # Ab yeh ek JSON string store karega
    match_score: int
    missing_keywords: List[str]

def parse_jd_node(state: AgentState) -> AgentState:
    prompt = f"""You are analyzing a job description. Extract the key technical skills, 
tools, and requirements mentioned in this job description.

Job Description:
{state['job_description']}

Return ONLY a JSON array of skill/keyword strings, nothing else. Example format:
["Python", "AWS", "Docker", "REST APIs"]
"""
    response = llm.invoke(prompt)
    try:
        skills = json.loads(response.content)
    except:
        skills = [response.content]
    
    state["parsed_skills"] = skills
    return state    


def retrieve_resume_chunks_node(state: AgentState) -> AgentState:
    skills_query = " ".join(state["parsed_skills"])
    chunks = search_resume_chunks(state["user_id"], skills_query, n_results=5)
    state["relevant_chunks"] = chunks
    return state


def tailor_content_node(state: AgentState) -> AgentState:
    chunks_text = "\n".join(state["relevant_chunks"])
    prompt = f"""You are a professional resume writer. You are given the candidate's 
ORIGINAL resume (full text) and a job description. Rewrite the ENTIRE resume to better 
match this job.

Rules:
- Keep factual details (company names, dates, degree, CGPA) unchanged.
- Rewrite bullet points to naturally emphasize skills/keywords relevant to this job.
- Do NOT invent new experience or skills not present in the original resume.

Job Description:
{state['job_description']}

Relevant Resume Sections:
{chunks_text}

Original Full Resume:
{state['full_resume_text']}

CRITICAL: Return ONLY a valid JSON object representing the resume, nothing else. 
Use this exact structure:
{{
  "name": "Candidate Name",
  "contact": "email | phone | links",
  "summary": "Tailored professional summary",
  "skills": ["Skill 1", "Skill 2"],
  "experience": [
    {{
      "role": "Job Title",
      "company": "Company Name",
      "duration": "Dates",
      "bullets": ["Achievement 1", "Achievement 2"]
    }}
  ],
  "projects": [
    {{
      "title": "Project Name",
      "tech_stack": "Tech used",
      "bullets": ["Detail 1", "Detail 2"]
    }}
  ],
  "education": [
    {{
      "degree": "Degree Name",
      "institution": "University/College",
      "year": "Year of passing"
    }}
  ]
}}
"""
    response = llm.invoke(prompt)
    # Removing any markdown formatting if LLM adds it (like ```json ... ```)
    clean_json = response.content.replace("```json", "").replace("```", "").strip()
    state["tailored_content"] = clean_json
    return state


def score_and_gaps_node(state: AgentState) -> AgentState:
    chunks_text = "\n".join(state["relevant_chunks"])
    prompt = f"""Compare the candidate's resume content against the job description's 
required skills below.

Required Skills: {', '.join(state['parsed_skills'])}

Candidate's Resume Content:
{chunks_text}

Return ONLY a JSON object in this exact format:
{{"match_score": <number 0-100>, "missing_keywords": ["skill1", "skill2"]}}
"""
    response = llm.invoke(prompt)
    try:
        result = json.loads(response.content)
        state["match_score"] = result.get("match_score", 0)
        state["missing_keywords"] = result.get("missing_keywords", [])
    except:
        state["match_score"] = 0
        state["missing_keywords"] = []
    return state


def build_resume_graph():
    graph = StateGraph(AgentState)

    graph.add_node("parse_jd", parse_jd_node)
    graph.add_node("retrieve_chunks", retrieve_resume_chunks_node)
    graph.add_node("tailor_content", tailor_content_node)
    graph.add_node("score_and_gaps", score_and_gaps_node)

    graph.set_entry_point("parse_jd")
    graph.add_edge("parse_jd", "retrieve_chunks")
    graph.add_edge("retrieve_chunks", "tailor_content")
    graph.add_edge("tailor_content", "score_and_gaps")
    graph.add_edge("score_and_gaps", END)

    return graph.compile()

resume_workflow = build_resume_graph()