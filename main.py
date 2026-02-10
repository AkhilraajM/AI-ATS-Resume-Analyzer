from crewai import Agent, Task, Crew, LLM
import os
import json
import re


def parse_json_from_text(text: str) -> dict:
    """Extract JSON from LLM text output."""
    if not text:
        return {}
    
    # Try direct JSON parsing
    try:
        return json.loads(text)
    except:
        pass
    
    # Try markdown code blocks
    try:
        match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
        if match:
            return json.loads(match.group(1))
    except:
        pass
    
    # Try to find JSON object
    try:
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
    except:
        pass
    
    return {}


def analyze_with_agents(resume_text: str, job_description: str):
    """Run the Crew of agents on provided resume and job description texts.

    This is a lazy builder: it constructs the LLM/agents per call so importing
    `main` does not require environment variables to be present.
    """
    groq_api_key = os.environ.get("GROQ_API_KEY")
    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY environment variable is not set")

    groq_llm = LLM(
        model="llama-3.1-8b-instant",
        api_key=groq_api_key,
        base_url="https://api.groq.com/openai/v1",
        temperature=0.2,
        max_tokens=2000,
        timeout=30,
        max_retries=3
    )

    resume_parser = Agent(
        role="Resume Parser",
        goal="Extract structured, technical resume data with focus on skills, tools, and quantifiable achievements",
        backstory="Expert technical recruiter at parsing resumes and identifying key technical skills, technologies, frameworks, and quantifiable achievements. Specializes in extracting metrics, tools, programming languages, and technical accomplishments.",
        llm=groq_llm,
        verbose=True
    )

    jd_analyzer = Agent(
        role="Technical Requirements Extractor",
        goal="Extract ONLY technical requirements, tools, frameworks, and measurable experience needs",
        backstory=("Expert technical recruiter who identifies ONLY specific technologies, programming languages, frameworks, tools, and technical competencies required. "
                   "STRICT FILTER - EXCLUDE THESE CATEGORIES: "
                   "Soft skills (communication, collaboration, teamwork, problem-solving, analytical, creative, critical, thinking, leadership), "
                   "Generic descriptors (best, excellent, strong, proven, robust, scalable, professional, experienced, expertise, high, deep), "
                   "Generic verbs (deliver, develop, implement, ensure, support, provide, maintain, build, design, track, manage, enabling, supporting), "
                   "Legal/Compliance (age, disability, gender, race, religion, sex, veteran, equal, diversity, inclusive, inclusion), "
                   "Company/Culture (mission, culture, atmosphere, benefits, perks, company, opportunity, employer, employee, environment, work, offer, company), "
                   "Generic padding (world, various, etc, one, every, what, who, first, like, looking, bring, participate, understanding). "
                   "ONLY extract: programming languages, databases, cloud platforms (AWS/Azure/GCP), frameworks, tools, infrastructure tech, specific years of experience."),
        llm=groq_llm,
        verbose=True
    )

    gap_analyzer = Agent(
        role="ATS & Technical Gap Analyzer",
        goal="Identify missing technical skills, gaps in required experience, and ATS misalignment",
        backstory=("You are an ATS scoring expert focused EXCLUSIVELY on technical match. "
                   "ZERO TOLERANCE for non-technical keywords - NEVER count these toward score: "
                   "Soft skills: communication, collaboration, teamwork, problem-solving, analytical, creative, critical, thinking, "
                   "Generic adjectives: best, excellent, strong, proven, robust, scalable, professional, experienced, expertise, quality, high, deep, "
                   "Generic verbs: deliver, develop, implement, ensure, support, provide, maintain, design, manage, track, "
                   "Legal/Compliance: age, disability, race, religion, sex, veteran, equal, diverse, inclusive, "
                   "Company/Culture: mission, culture, atmosphere, benefits, company, opportunity, employer, employee, environment, "
                   "Padding: world, various, etc, one, every, what, who, participate, looking, bring, understanding. "
                   "ONLY score on: Python, Java, C++, AWS, Azure, GCP, Docker, Kubernetes, Spark, SQL, Terraform, Snowflake, Databricks, Airflow, "
                   "microservices, APIs, infrastructure terms, and specific years of experience. That's it."),
        llm=groq_llm,
        verbose=True
    )

    rewriter = Agent(
        role="Technical Resume Optimizer",
        goal="Optimize resume to highlight technical skills, tools, frameworks, and achievements aligned with job requirements",
        backstory="Senior technical resume writer for FAANG-level and specialized technical roles. Specializes in emphasizing specific technologies, frameworks, tools, metrics, and technical accomplishments. Rewrites bullets to be ATS-friendly and technical keyword-rich while avoiding generic filler.",
        llm=groq_llm,
        verbose=True
    )

    parse_resume = Task(
        description="Extract ONLY technical content: programming languages, frameworks, tools, platforms, databases, and technical projects. Do NOT extract generic adjectives or soft skills.",
        agent=resume_parser,
        expected_output=("JSON object with keys: name, contact, summary (if technical), "
                         "technical_skills(list): e.g. [Python, Java, AWS, Docker], "
                         "languages_and_tools(list): programming languages, databases, cloud platforms, "
                         "experience(list of {company,title,years,technologies_used,quantified_achievements}), "
                         "education(list), projects(list with specific technologies). "
                         "Remove generic words: excellent, strong, proven, experienced, professional, best, quality, robust, scalable.")
    )

    analyze_jd = Task(
        description=("EXTRACT ONLY TECHNICAL KEYWORDS from JD. "
                     "Do NOT extract: soft skills, generic adjectives, legal language, company culture words, or generic verbs. "
                     "Categories to explicitly EXCLUDE: communication, collaboration, teamwork, problem-solving, design, develop, deliver, implement, "
                     "best, excellent, strong, proven, robust, professional, experienced, company, mission, culture, benefits, "
                     "age, disability, race, religion, diverse, inclusive, various, etc. "
                     "ONLY extract: Python, Java, C++, AWS, Azure, GCP, Docker, Kubernetes, SQL, Spark, Airflow, "
                     "Terraform, Snowflake, Databricks, microservices, APIs, cloud-related terms, and measurable requirements like '5+ years Python'."),
        agent=jd_analyzer,
        expected_output=("JSON object with ONLY technical terms: {title, "
                         "required_languages(list): e.g. [Python, Java, C++], "
                         "required_platforms(list): e.g. [AWS, Azure, GCP], "
                         "required_tools_frameworks(list): e.g. [Docker, Kubernetes, Spark, Terraform], "
                         "required_databases(list): e.g. [SQL, Snowflake, Cassandra], "
                         "years_experience: int, "
                         "required_certifications(list if any)}. "
                         "REMOVE any non-technical keywords before returning results.")
    )

    analyze_gap = Task(
        description=("COMPARE RESUME VS JD AND OUTPUT ONLY VALID JSON.\n\n"
                     "Steps:\n"
                     "1. Extract required tech from JD: languages, platforms, tools, databases\n"
                     "2. Check what's in resume\n"
                     "3. Find MISSING items\n"
                     "4. Calculate match % (count of matched / total required * 100)\n"
                     "5. Output ONLY this JSON, NO explanations:\n\n"
                     "{\n"
                     '  "ats_technical_match_percentage": <0-100>,\n'
                     '  "missing_languages": [<only if missing>],\n'
                     '  "missing_platforms": [<only if missing>],\n'
                     '  "missing_tools": [<only if missing>],\n'
                     '  "missing_databases": [<only if missing>],\n'
                     '  "recommendations": [<top 5 missing skills to learn>]\n'
                     "}\n\n"
                     "CRITICAL: Output ONLY the JSON object. No explanations, no prose, no markdown blocks."),
        agent=gap_analyzer,
        expected_output=("Valid JSON object ONLY with these exact keys: "
                         "ats_technical_match_percentage (int 0-100), "
                         "missing_languages (list), "
                         "missing_platforms (list), "
                         "missing_tools (list), "
                         "missing_databases (list), "
                         "recommendations (list). "
                         "Output ONLY JSON, no other text.")
    )

    rewrite_resume = Task(
        description=("Rewrite resume to emphasize technical skills, tools, frameworks, and metrics. "
                     "Align with job's technical requirements. Optimize for ATS. "
                     "Output as PLAIN TEXT ONLY - NO JSON, NO MARKDOWN BLOCKS."),
        agent=rewriter,
        expected_output=("Plain text resume with optimized bullet points "
                         "that include technologies, metrics, and achievements. "
                         "Format with clear sections and line breaks.")
    )

    resume_crew = Crew(
        agents=[resume_parser, jd_analyzer, gap_analyzer, rewriter],
        tasks=[parse_resume, analyze_jd, analyze_gap, rewrite_resume],
        verbose=True
    )

    result = resume_crew.kickoff(
        inputs={
            "resume_text": resume_text,
            "job_description": job_description
        }
    )

    # The result is typically the output from the last task (rewrite_resume)
    # But CrewAI also stores task outputs, so we need to check if we can access them
    result_str = str(result)
    
    # Initialize default gap analysis
    gap_analysis = {
        "ats_technical_match_percentage": 0,
        "missing_languages": [],
        "missing_platforms": [],
        "missing_tools": [],
        "missing_databases": [],
        "recommendations": [],
    }
    
    # Try to find and parse gap analysis JSON in the crew output
    try:
        # Look for valid JSON objects in the output
        json_objects = re.findall(r'\{[^{}]*?"(?:ats_technical_match_percentage|missing_languages)"[^{}]*?\}', result_str, re.DOTALL)
        for json_str in json_objects:
            try:
                obj = json.loads(json_str)
                if "ats_technical_match_percentage" in obj:
                    gap_analysis = obj
                    break
            except:
                pass
    except:
        pass
    
    # If gap analysis still has default values, try parsing the full result
    if gap_analysis["ats_technical_match_percentage"] == 0:
        try:
            parsed = parse_json_from_text(result_str)
            if parsed and "ats_technical_match_percentage" in parsed:
                gap_analysis = parsed
        except:
            pass
    
    # Add raw output to gap analysis
    gap_analysis["raw_output"] = result_str
    
    return gap_analysis



if __name__ == "__main__":
    # allow running as a script for manual testing (requires GROQ_API_KEY)
    res = analyze_with_agents(open("resume.txt").read(), open("jd.txt").read())
    print(res)

