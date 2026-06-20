import pdfplumber
import docx
from io import BytesIO
import json
from fpdf import FPDF

def extract_text_from_pdf(file_bytes: bytes) -> str:
    text = ""
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text

def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = docx.Document(BytesIO(file_bytes))
    text = "\n".join([para.text for para in doc.paragraphs])
    return text

def chunk_text(text: str, chunk_size: int = 300) -> list[str]:
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    chunks = []
    current_chunk = ""
    for line in lines:
        if len(current_chunk) + len(line) < chunk_size:
            current_chunk += " " + line
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = line
    if current_chunk:
        chunks.append(current_chunk.strip())
    return chunks


# ─── generate_pdf_from_json ─────────────────────────────────────────────────

UNICODE_MAP = {
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2022": "-",
    "\u2026": "...",
    "\u00a0": " ",
}

def clean(text) -> str:
    """Sanitize any value to a latin-1-safe string for core fpdf fonts."""
    s = str(text)
    for uni, ascii_eq in UNICODE_MAP.items():
        s = s.replace(uni, ascii_eq)
    return s.encode("latin-1", "ignore").decode("latin-1")


def generate_pdf_from_json(resume_data: dict) -> bytes:
    pdf = FPDF()

    pdf.set_margins(left=15, top=15, right=15)
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    PAGE_W = pdf.w - pdf.l_margin - pdf.r_margin

    # Name & Contact
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_x(pdf.l_margin)
    pdf.cell(PAGE_W, 10, clean(resume_data.get("name", "Candidate Name")), align="C")
    pdf.ln(10)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(pdf.l_margin)
    pdf.cell(PAGE_W, 8, clean(resume_data.get("contact", "")), align="C")
    pdf.ln(8)
    pdf.ln(5)

    def add_section_title(title: str):
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_x(pdf.l_margin)
        pdf.cell(PAGE_W, 8, clean(title.upper()))
        pdf.ln(8)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(2)

    def safe_multi_cell(text: str, h: int = 6):
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(PAGE_W, h, clean(text))

    # Summary
    if resume_data.get("summary"):
        add_section_title("Summary")
        pdf.set_font("Helvetica", "", 10)
        safe_multi_cell(resume_data["summary"])
        pdf.ln(5)

    # Skills
    if resume_data.get("skills"):
        add_section_title("Skills")
        pdf.set_font("Helvetica", "", 10)
        skills = resume_data["skills"]
        skills_text = ", ".join([str(s) for s in skills]) if isinstance(skills, list) else str(skills)
        safe_multi_cell(skills_text)
        pdf.ln(5)

    # Experience
    if resume_data.get("experience"):
        add_section_title("Experience")
        for exp in resume_data["experience"]:
            if not isinstance(exp, dict):
                continue
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_x(pdf.l_margin)
            pdf.cell(PAGE_W, 6, clean(f"{exp.get('role', '')} | {exp.get('company', '')}"))
            pdf.ln(6)

            pdf.set_font("Helvetica", "I", 9)
            pdf.set_x(pdf.l_margin)
            pdf.cell(PAGE_W, 6, clean(exp.get("duration", "")))
            pdf.ln(6)

            pdf.set_font("Helvetica", "", 10)
            bullets = exp.get("bullets", [])
            if isinstance(bullets, list):
                for bullet in bullets:
                    b = str(bullet).strip()
                    if b:
                        safe_multi_cell(f"- {b}")
            elif isinstance(bullets, str):
                for bullet in bullets.split("\n"):
                    b = bullet.strip()
                    if b:
                        safe_multi_cell(f"- {b}")
            pdf.ln(3)

    # Projects
    if resume_data.get("projects"):
        add_section_title("Projects")
        for proj in resume_data["projects"]:
            if not isinstance(proj, dict):
                continue
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_x(pdf.l_margin)
            pdf.cell(PAGE_W, 6, clean(proj.get("title", "")))
            pdf.ln(6)

            if proj.get("tech_stack"):
                pdf.set_font("Helvetica", "I", 9)
                pdf.set_x(pdf.l_margin)
                pdf.cell(PAGE_W, 6, clean(f"Tech Stack: {proj.get('tech_stack')}"))
                pdf.ln(6)

            pdf.set_font("Helvetica", "", 10)
            bullets = proj.get("bullets", [])
            if isinstance(bullets, list):
                for bullet in bullets:
                    b = str(bullet).strip()
                    if b:
                        safe_multi_cell(f"- {b}")
            elif isinstance(bullets, str):
                for bullet in bullets.split("\n"):
                    b = bullet.strip()
                    if b:
                        safe_multi_cell(f"- {b}")
            pdf.ln(3)

    # Education
    if resume_data.get("education"):
        add_section_title("Education")
        for edu in resume_data["education"]:
            if not isinstance(edu, dict):
                continue
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_x(pdf.l_margin)
            pdf.cell(PAGE_W, 6, clean(edu.get("degree", "")))
            pdf.ln(6)

            pdf.set_font("Helvetica", "", 10)
            pdf.set_x(pdf.l_margin)
            pdf.cell(PAGE_W, 6, clean(f"{edu.get('institution', '')} - {edu.get('year', '')}"))
            pdf.ln(6)
            pdf.ln(3)

    # FIX: fpdf2's newer versions return bytearray from output(dest="S"),
    # not a str — so .encode("latin-1") was crashing. Just cast to bytes.
    return bytes(pdf.output(dest="S"))