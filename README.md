# AI ATS Resume Analyzer
A small web tool that reviews a resume against a job description and suggests improvements.

## Features
- Compare a resume with a job description
- Provide suggestions to improve relevance and phrasing
- Simple web UI served from the `static/` folder

## Requirements
- Python 3.8+
- Dependencies listed in `requirements.txt`

## Quickstart (Windows)

1. Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\\Scripts\\Activate.ps1
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the development server (the project uses an ASGI app in `server.py`):

```bash
uvicorn server:app --reload
```

4. Open the app in your browser at:

```
http://127.0.0.1:8000
```

## Project layout

- `server.py` — ASGI/FastAPI server that serves endpoints and the frontend
- `main.py` — helper/cli (if present)
- `jd.txt` — example job description file
- `resume.txt` — example resume file
- `static/` — frontend static files (`index.html`, `app.js`, `style.css`)

## Usage
- Use the web UI in `static/index.html` to upload or paste a resume and job description.
- The server will analyze and return suggestions.

## Development
- Update code, then restart the server (or use `--reload` with `uvicorn`).

## Contributing
- Open an issue or submit a PR with improvements.

## License
No license specified. Add a `LICENSE` file if you want to set one.

---

## Crew AI — Overview

Crew AI is an architecture and design pattern that treats small, focused AI agents as members of a crew who collaborate to solve complex tasks. Each agent has a clear role and limited responsibility (for example: `Researcher`, `Editor`, `Reviewer`, `Summarizer`), and a lightweight coordinator routes work between them and combines outputs. This approach makes system behavior more explainable, modular, and easier to extend.

## How the agents are made as a crew

- **Roles & responsibilities:** Define concise role descriptions and success criteria for each agent (what input it expects and what output it must produce).
- **Internal prompts / skill definitions:** Implement each agent as a prompt or small model pipeline specialized for its role (e.g., a `GrammarEditor` prompt that only rewrites sentences for clarity).
- **Tools & access control:** Give agents limited tool access (APIs, retrieval, external scoring) so they can perform their task without overreaching.
- **Coordinator (conductor):** A small orchestration layer assigns subtasks, validates outputs against role criteria, and resolves conflicts (majority voting, confidence thresholds, or human-in-the-loop).
- **Shared context & memory:** Use a shared context store (conversation history, retrieval index, or ephemeral memory) to let agents build on each other's work while keeping provenance for audit.
- **Iteration & checkpoints:** Agents work in short, verifiable steps—each produces a discrete artifact that the coordinator or another agent can inspect, comment on, and revise.
- **Extensibility:** Add new crew members by defining a role, prompt template, and the inputs/outputs it needs—no monolithic model changes required.

## Design & Principles

- **Single Responsibility:** Keep each agent small and focused.
- **Composability:** Combine agents to form higher-level behaviors.
- **Observability:** Log role inputs/outputs and decisions for traceability.
- **Safety & constraints:** Encode constraints in prompts and enforce them in the coordinator to reduce unsafe outputs.

## Quick integration notes

- The repository's existing API and frontend can be extended to spin up role-specific handlers (server endpoints or worker functions) that implement each agent's prompt and tool calls.
- Start by modelling the flow for one task (e.g., resume critique): `Analyzer` -> `Scorer` -> `Editor` -> `Finalizer`.

## Suggested LinkedIn post

Short blurb to share this repo on LinkedIn:

"Excited to share 'AI Resume Reviewer and Improver' — a small project that demonstrates a Crew AI pattern: multiple lightweight agents collaborating to analyze and improve resumes against job descriptions. See the repo for architecture notes and a simple web demo. Feedback and contributions welcome!"

Key highlights to mention:
- Crew AI pattern: small specialized agents working together
- Modular prompts & orchestration for explainability
- Simple demo: upload resume + job description to get improvement suggestions

---
If you want the README expanded (examples, API docs, screenshots), tell me what to include and I’ll update it.

## How this project implements Crew AI (what `main.py` uses)

This repository contains a concrete, minimal implementation of the Crew AI pattern in `main.py`. The script wires together small, role-focused agents and a lightweight coordinator to perform resume analysis and optimization. Key points:

- **Library & LLM:** Uses a `crewai` abstraction (`Agent`, `Task`, `Crew`, `LLM`) and configures an LLM client using the `GROQ_API_KEY` environment variable. The code initializes an `LLM` with `model="llama-3.1-8b-instant"`, `temperature=0.2`, timeouts, and retry settings.
- **Agents (roles):** Defines four focused agents: `Resume Parser`, `Technical Requirements Extractor` (JD analyzer), `ATS & Technical Gap Analyzer`, and `Technical Resume Optimizer` (rewriter). Each agent is given a concise `role`, `goal`, and `backstory` that constrains its expected behavior.
- **Tasks & strict outputs:** Each agent is wrapped in a `Task` with a clear `description` and `expected_output` schema. Several tasks explicitly require machine-readable JSON only (no prose or markdown) to make orchestration deterministic and easier to parse.
- **Coordinator (Crew):** The `Crew` object composes the agents and tasks, and `kickoff` runs the pipeline. The coordinator collects task outputs and returns the final artifact (typically the rewritten resume or gap analysis JSON).
- **Robust parsing & validation:** `main.py` includes helpers (e.g., `parse_json_from_text`) and heuristics to extract valid JSON from noisy LLM outputs and to locate the `gap_analysis` object with keys such as `ats_technical_match_percentage`, `missing_languages`, `missing_platforms`, `missing_tools`, `missing_databases`, and `recommendations`.
- **Script entrypoint:** Running `python main.py` (after setting `GROQ_API_KEY`) will read `resume.txt` and `jd.txt` and print the gap analysis. This script mode is intended for manual testing and demonstration.

Quick run notes (PowerShell):

```powershell
$env:GROQ_API_KEY = 'your_groq_api_key_here'
python main.py
```

Security note: Keep your `GROQ_API_KEY` private and do not commit it to version control.

If you want, I can expand this section with example outputs, a sample agent prompt template, or a small diagram showing the agent flow.
