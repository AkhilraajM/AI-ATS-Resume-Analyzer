from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import re
import json

# agent wrapper will be imported lazily inside the endpoint to avoid
# requiring `crewai` at module-import time

app = FastAPI(title="AI ATS Resume Analyzer")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Serve static frontend assets at /static and index at /
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def root():
    return FileResponse("static/index.html")


class Texts(BaseModel):
    resume: str
    jd: str


def _remove_company_sections(text: str):
    """Remove lines that are clearly company/benefits/perks/about-company copy.

    This is a conservative line-based filter: any line containing common headings
    like 'perks', 'benefits', 'about the company', etc. will be dropped so those
    phrases are not counted as JD-required keywords for ATS scoring.
    """
    if not text:
        return text
    skip_keywords = (
        "perks",
        "benefits",
        "about the company",
        "about us",
        "what we offer",
        "company overview",
        "why join",
        "our benefits",
        "we offer",
        "what we provide",
    )
    out_lines = []
    for line in text.splitlines():
        low = line.strip().lower()
        # drop short heading-like lines or lines that contain skip keywords
        if any(k in low for k in skip_keywords):
            continue
        out_lines.append(line)
    return "\n".join(out_lines)


def parse_agent_json(text: str) -> dict:
    """Try to extract JSON from agent output text."""
    if not text:
        return {}
    
    text_str = str(text)
    
    # Try direct JSON parsing first
    try:
        return json.loads(text_str)
    except:
        pass

    # Try to extract JSON from markdown code blocks
    try:
        match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text_str, re.DOTALL)
        if match:
            return json.loads(match.group(1))
    except:
        pass

    # Try to find JSON object in text - look for complete objects with gap analysis fields
    try:
        # Look for objects containing ats or missing fields
        matches = re.findall(r'\{[^{}]*(?:"(?:ats_technical_match_percentage|missing_languages|missing_platforms|missing_tools|missing_databases)"[^{}]*)+.*?\}', text_str, re.DOTALL)
        for match_str in matches:
            try:
                obj = json.loads(match_str)
                if any(k in obj for k in ['ats_technical_match_percentage', 'missing_languages']):
                    return obj
            except:
                pass
    except:
        pass

    # Fallback: try to extract simple key: value or labelled lines and build dict
    out = {}

    # Extract ATS Technical Match Percentage
    perc_patterns = [
        r'"ats_technical_match_percentage"\s*:\s*(\d+)',
        r'ats.?technical.?match.?percentage["\s:]*(\d+)',
        r'ats\s+score["\s:]*(\d+)',
    ]
    for pattern in perc_patterns:
        perc_match = re.search(pattern, text_str, re.IGNORECASE)
        if perc_match:
            try:
                out["ats_technical_match_percentage"] = int(perc_match.group(1))
                break
            except:
                pass

    # Extract arrays for missing items - look for patterns like: ["Python", "Java"]
    for key in ("missing_languages", "missing_platforms", "missing_tools", "missing_databases"):
        # Try JSON array format: "missing_languages": ["Python", "Java"]
        pattern = rf'"{key}"\s*:\s*\[(.*?)\]'
        m = re.search(pattern, text_str, re.IGNORECASE)
        if m:
            try:
                array_str = '[' + m.group(1) + ']'
                items = json.loads(array_str)
                out[key] = [str(x) for x in items]
                continue
            except:
                pass
        
        # Try text line format: Missing Languages: Python, Java
        label = key.replace("missing_", "Missing ").replace("_", " ")
        m = re.search(rf'{re.escape(label)}\s*[:=]\s*(.*?)(?:\n|$)', text_str, re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            if not val or val.lower() in ("none", "n/a", "-", "[]"):
                out[key] = []
            else:
                # Remove quotes and split
                val = re.sub(r'[\[\]"\']', '', val)
                parts = re.split(r'[\,;]', val)
                parts = [p.strip() for p in parts if p.strip()]
                out[key] = parts

    # Ensure all gap analysis fields exist
    if "ats_technical_match_percentage" not in out:
        out["ats_technical_match_percentage"] = 0
    for key in ("missing_languages", "missing_platforms", "missing_tools", "missing_databases"):
        if key not in out:
            out[key] = []

    # Extract Recommendations section
    recs = []
    rec_patterns = [
        r'"recommendations"\s*:\s*\[(.*?)\]',
        r'Recommendations\s*[:=]?\s*\n(.*?)(?:\n\s*\n|\Z)',
    ]
    for pattern in rec_patterns:
        rec_match = re.search(pattern, text_str, re.IGNORECASE | re.DOTALL)
        if rec_match:
            try:
                block = rec_match.group(1)
                # Try parsing as JSON array
                try:
                    recs = json.loads('[' + block + ']')
                except:
                    # Parse as bullet list
                    lines = re.split(r'\n|\r', block)
                    for line in lines:
                        line = line.strip()
                        if not line:
                            continue
                        # Remove leading bullets, numbers, and quotes
                        line = re.sub(r'^[-\*\d\.\)\s"\']+', '', line)
                        line = re.sub(r'["\',]*$', '', line)
                        if line:
                            recs.append(line)
                if recs:
                    break
            except:
                pass

    if recs:
        out["recommendations"] = recs

    return out


def extract_resume_from_output(text: str) -> str:
    """Extract plain text resume from agent output and unescape it."""
    if not text:
        return ""
    
    text_str = str(text)
    
    # Unescape common escape sequences
    text_str = text_str.replace('\\n', '\n')
    text_str = text_str.replace('\\t', '\t')
    text_str = text_str.replace('\\r', '\r')
    text_str = text_str.replace('\\"', '"')
    text_str = text_str.replace("\\'", "'")
    
    # Try to find "Optimized Resume" section
    match = re.search(r'(?:\*\*)?Optimized Resume(?:\s|[:\-])*?(?:\*\*)?(.+?)(?:\*\*|```|Full Agent|$)', text_str, re.DOTALL | re.IGNORECASE)
    if match:
        content = match.group(1).strip()
        # Remove JSON blocks
        content = re.sub(r'```(?:json)?.*?```', '', content, flags=re.DOTALL)
        # Clean up markdown
        content = re.sub(r'\*\*(.+?)\*\*', r'\1', content)
        content = re.sub(r'#+\s+', '', content)
        content = re.sub(r'\n\s*\n+', '\n\n', content)
        return content.strip()
    
    # Try to extract from first substantial text (skip initial analysis)
    lines = text_str.split('\n')
    resume_lines = []
    in_resume = False
    
    for line in lines:
        # Look for resume section markers
        if re.search(r'(resume|experience|education|technical skills|summary)\s*[:\-]?', line, re.IGNORECASE):
            in_resume = True
        
        # Skip JSON blocks
        if '```' in line or '{' in line and '"' in line:
            in_resume = False
            continue
        
        # Skip analysis text
        if re.search(r'(gap|missing|match|extract|analysis)', line, re.IGNORECASE) and len(line) > 100:
            continue
        
        if in_resume and line.strip():
            resume_lines.append(line)
    
    if resume_lines:
        result = '\n'.join(resume_lines[:100])  # Limit to first 100 lines
        return result.strip()
    
    # Fallback: return first 1000 chars of cleaned text
    return text_str[:2000].strip()


@app.post("/api/analyze")
def analyze(payload: Texts):
    # strip obvious company/perks/about-company lines from the JD before sending to agents
    clean_jd = _remove_company_sections(payload.jd)

    agent_output = None
    try:
        # import lazily so the server can run even if `crewai` is not installed
        from main import analyze_with_agents
        # pass the cleaned JD into the agent pipeline so the gap analyzer sees the same
        agent_output = analyze_with_agents(payload.resume, clean_jd)
    except Exception as e:
        return {
            "error": str(e),
            "ats_score": 0,
            "matched_keywords": [],
            "missing_keywords": [],
            "recommendations": [],
            "resume_optimized": "",
            "agent": None
        }

    # Extract structured data from agent output
    ats_score = 0
    missing_languages = []
    missing_platforms = []
    missing_tools = []
    missing_databases = []
    recommendations = []
    profile = None
    resume_optimized = ""

    try:
        # Parse agent output as JSON
        agent_data = parse_agent_json(str(agent_output))
        
        # Extract ATS score
        if "ats_technical_match_percentage" in agent_data and agent_data["ats_technical_match_percentage"]:
            ats_score = int(agent_data["ats_technical_match_percentage"])
        
        # Extract missing technologies
        missing_languages = agent_data.get("missing_languages", []) or []
        missing_platforms = agent_data.get("missing_platforms", []) or []
        missing_tools = agent_data.get("missing_tools", []) or []
        missing_databases = agent_data.get("missing_databases", []) or []
        
        # Extract recommendations
        recommendations = agent_data.get("recommendations", []) or []
        
        # Extract profile if present (for display)
        for key in ["name", "technical_skills", "experience", "education"]:
            if key in agent_data:
                profile = agent_data
                break
        
        # Extract optimized resume as plain text
        resume_optimized = extract_resume_from_output(str(agent_output))
        
    except Exception as e:
        pass

    # Combine missing keywords for display
    missing_keywords = missing_languages + missing_platforms + missing_tools + missing_databases
    missing_keywords = list(set(missing_keywords))  # Remove duplicates
    missing_keywords.sort()

    return {
        "ats_score": ats_score,
        "matched_keywords": [],
        "missing_keywords": missing_keywords,
        "missing_languages": missing_languages,
        "missing_platforms": missing_platforms,
        "missing_tools": missing_tools,
        "missing_databases": missing_databases,
        "recommendations": recommendations,
        "resume_optimized": resume_optimized,
        "profile": profile,
        "agent": agent_output,
    }

