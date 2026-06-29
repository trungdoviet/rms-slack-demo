import json
import re
import google.generativeai as genai
from config import Config

# Initialize Gemini if configured
if Config.is_gemini_configured():
    genai.configure(api_key=Config.GEMINI_API_KEY)

DEFAULT_JD = """
Role: Senior Full-Stack Engineer
Requirements:
- Strong Node.js/TypeScript backend experience.
- Front-end proficiency in React.js and modern CSS.
- Relational database experience (PostgreSQL schema design and index optimizations).
- Familiarity with event-driven background queues and system scalability.
"""

def screen_cv(cv_text: str, job_description: str = None) -> dict:
    """
    Sends the CV text to Gemini to analyze and evaluate candidate fit.
    Returns a structured dictionary conforming to candidate schema.
    """
    jd = job_description or DEFAULT_JD
    
    if Config.is_gemini_configured():
        try:
            model = genai.GenerativeModel('gemini-1.5-flash')
            
            prompt = f"""
            You are an expert technical recruiter. Analyze the following candidate CV text and screen it against the Job Description.
            
            Job Description:
            {jd}
            
            CV Text:
            {cv_text}
            
            You MUST return a JSON object ONLY, with no markdown code blocks or wrapper text. The JSON format must be:
            {{
              "name": "Full Name of Candidate",
              "email": "Email Address (or null)",
              "phone": "Phone Number (or null)",
              "fit_score": <integer score between 0 and 100 based on fit to JD requirements>,
              "raw_summary": "A 2-3 sentence summary of candidate experience and fit details.",
              "matched_skills": ["List of key skills matching JD"],
              "missing_skills": ["List of core skills missing or weak relative to JD"]
            }}
            """
            
            response = model.generate_content(prompt)
            # Remove any markdown code block wraps (```json ... ```)
            text_response = response.text.strip()
            if text_response.startswith("```"):
                text_response = re.sub(r"^```[a-zA-Z]*\n", "", text_response)
                text_response = re.sub(r"\n```$", "", text_response)
            
            return json.loads(text_response.strip())
        except Exception as e:
            print(f"Gemini CV Screen Error: {e}. Falling back to mock parser.")
            
    # Mock / Regex Fallback (Offline Mode)
    return _mock_cv_screen(cv_text)

def parse_slack_feedback(feedback_text: str) -> dict:
    """
    Parses unstructured Slack feedback comments using Gemini to extract a structured review.
    """
    if Config.is_gemini_configured():
        try:
            model = genai.GenerativeModel('gemini-1.5-flash')
            
            prompt = f"""
            You are an AI assistant helping a recruitment team. Parse the following interviewer Slack message and extract a structured score and verdict.
            
            Slack message:
            "{feedback_text}"
            
            You MUST return a JSON object ONLY, with no markdown code blocks or wrapper text. The JSON format must be:
            {{
              "interviewer_name": "Name of interviewer (e.g. 'John Doe' or extract if mentioned in message, else default to 'Interviewer')",
              "verdict": "HIRE" or "NO_HIRE" (Evaluate based on sentiment),
              "score": <integer score between 0 and 100 representing positive feedback level>,
              "comments": "Short summary of pros and cons mentioned"
            }}
            """
            
            response = model.generate_content(prompt)
            text_response = response.text.strip()
            if text_response.startswith("```"):
                text_response = re.sub(r"^```[a-zA-Z]*\n", "", text_response)
                text_response = re.sub(r"\n```$", "", text_response)
                
            return json.loads(text_response.strip())
        except Exception as e:
            print(f"Gemini Slack Parse Error: {e}. Falling back to mock parser.")
            
    # Mock Fallback (Offline Mode)
    return _mock_slack_parse(feedback_text)

# --- Fallback Parsers (Regular Expressions & Rules) ---

def _mock_cv_screen(cv_text: str) -> dict:
    # Heuristics to find Name
    name = "New Candidate"
    lines = [line.strip() for line in cv_text.split('\n') if line.strip()]
    if lines:
        # Check first line
        if len(lines[0]) < 30 and not any(x in lines[0].lower() for x in ['cv', 'resume', 'email', 'phone']):
            name = lines[0]
            
    # Heuristics to find Email
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', cv_text)
    email = email_match.group(0) if email_match else "unknown@example.com"
    
    # Heuristics to find Phone
    phone_match = re.search(r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', cv_text)
    phone = phone_match.group(0) if phone_match else "Not provided"

    # Analyze skills to generate score
    cv_lower = cv_text.lower()
    skills_pool = {
        "Node.js": ["node", "nodejs"],
        "React": ["react", "reactjs", "react.js"],
        "TypeScript": ["typescript", "ts"],
        "PostgreSQL": ["postgres", "postgresql", "sql"],
        "Docker": ["docker", "container"],
        "Python": ["python", "django", "flask"]
    }
    
    matched = []
    missing = []
    
    for skill, keywords in skills_pool.items():
        if any(kw in cv_lower for kw in keywords):
            matched.append(skill)
        else:
            missing.append(skill)
            
    # Compute score based on matching core stack (Node, React, Postgres, TS)
    core_stack = ["Node.js", "React", "TypeScript", "PostgreSQL"]
    matched_core = [s for s in core_stack if s in matched]
    fit_score = 40 + (len(matched_core) * 15) + (len(matched) * 2)
    fit_score = min(98, fit_score)
    
    return {
        "name": name,
        "email": email,
        "phone": phone,
        "fit_score": fit_score,
        "raw_summary": f"Candidate {name} showing experience with {', '.join(matched) if matched else 'no detected skills'}. Evaluated offline via regex rules.",
        "matched_skills": matched,
        "missing_skills": missing
    }

def _mock_slack_parse(text: str) -> dict:
    lower_text = text.lower()
    
    # Check verdict
    verdict = "HIRE"
    if "no hire" in lower_text or "not hire" in lower_text or "dont hire" in lower_text or "reject" in lower_text:
        verdict = "NO_HIRE"
    
    # Try to extract score
    score = 75 # default
    score_match = re.search(r'(\d+)\s*/\s*10', text)
    if score_match:
        score = int(score_match.group(1)) * 10
    else:
        score_match_100 = re.search(r'score\s*[:=]?\s*(\d+)', lower_text)
        if score_match_100:
            score = int(score_match_100.group(1))
            
    # Try to extract name
    interviewer = "Interviewer (Slack)"
    if "interviewed by" in lower_text:
        match = re.search(r'interviewed by\s+([a-zA-Z\s]+)', text, re.IGNORECASE)
        if match:
            interviewer = match.group(1).strip()
            
    # Pros/cons summary
    pros = []
    cons = []
    if "but" in lower_text:
        parts = text.split("but")
        pros.append(parts[0].strip()[:60] + "...")
        cons.append(parts[1].strip()[:60] + "...")
    else:
        pros.append(text[:80] + "...")
        
    return {
        "interviewer_name": interviewer,
        "verdict": verdict,
        "score": score,
        "comments": f"Pros: {', '.join(pros)} | Cons: {', '.join(cons)}" if cons else pros[0]
    }
