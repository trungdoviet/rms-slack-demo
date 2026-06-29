import os
import sys
sys.modules['google._upb'] = None
sys.modules['google._upb._message'] = None
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
import shutil
import json
from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from config import Config
import database
import cv_scanner
import slack_bot
import llm_engine

app = FastAPI(title="RMS Slack-Native Integration Demo API")

# Enable CORS for local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup handler
@app.on_event("startup")
def startup_event():
    print("Starting RMS Slack Integration Demo...")
    # 1. Initialize DB
    database.init_db()
    
    # 2. Start folder watch scanner
    cv_scanner.start_watching_cvs()
    # Run initial scan for pre-existing files in background
    cv_scanner.scan_existing_cvs()
    
    # 3. Start Slack Socket Mode bot listener
    slack_bot.start_slack_socket_bot()

# --- API Models ---
class StatusUpdate(BaseModel):
    status: str

class FeedbackInsert(BaseModel):
    interviewer_name: str
    verdict: str
    score: int
    comments: str

class SettingsUpdate(BaseModel):
    gemini_key: str
    slack_bot_token: str
    slack_app_token: str
    slack_channel: str

# --- REST Endpoints ---

@app.get("/api/candidates")
def get_candidates():
    candidates = database.get_all_candidates()
    # Hydrate matched/missing skills
    for c in candidates:
        try:
            c["matched_skills"] = json.loads(c["matched_skills"]) if c["matched_skills"] else []
        except:
            c["matched_skills"] = []
        try:
            c["missing_skills"] = json.loads(c["missing_skills"]) if c["missing_skills"] else []
        except:
            c["missing_skills"] = []
            
    return candidates

@app.get("/api/candidates/{candidate_id}")
def get_candidate_detail(candidate_id: int):
    cand = database.get_candidate(candidate_id)
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
        
    try:
        cand["matched_skills"] = json.loads(cand["matched_skills"]) if cand["matched_skills"] else []
    except:
        cand["matched_skills"] = []
    try:
        cand["missing_skills"] = json.loads(cand["missing_skills"]) if cand["missing_skills"] else []
    except:
        cand["missing_skills"] = []
        
    feedbacks = database.get_candidate_feedback(candidate_id)
    return {
        "candidate": cand,
        "feedbacks": feedbacks
    }

@app.post("/api/candidates/{candidate_id}/status")
def update_status(candidate_id: int, payload: StatusUpdate):
    cand = database.get_candidate(candidate_id)
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
        
    database.update_candidate_status(candidate_id, payload.status)
    return {"message": f"Status updated to {payload.status}"}

@app.post("/api/candidates/{candidate_id}/feedback")
def add_feedback(candidate_id: int, payload: FeedbackInsert):
    cand = database.get_candidate(candidate_id)
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
        
    database.insert_feedback(
        candidate_id=candidate_id,
        interviewer_name=payload.interviewer_name,
        verdict=payload.verdict,
        score=payload.score,
        comments=payload.comments
    )
    return {"message": "Feedback submitted successfully"}

@app.get("/api/settings")
def get_settings():
    return {
        "gemini_configured": Config.is_gemini_configured(),
        "slack_configured": Config.is_slack_configured(),
        "watch_dir": os.path.abspath(Config.CV_DIR),
        "slack_channel": Config.SLACK_CHANNEL_ID
    }

@app.post("/api/settings")
def save_settings(payload: SettingsUpdate):
    # Rewrite the .env file with new variables
    env_content = f"""GEMINI_API_KEY={payload.gemini_key}
SLACK_BOT_TOKEN={payload.slack_bot_token}
SLACK_APP_TOKEN={payload.slack_app_token}
SLACK_CHANNEL_ID={payload.slack_channel}
CV_DIR={Config.CV_DIR}
PORT={Config.PORT}
"""
    try:
        with open(".env", "w") as f:
            f.write(env_content)
        
        # Reload configuration class static variables
        Config.GEMINI_API_KEY = payload.gemini_key
        Config.SLACK_BOT_TOKEN = payload.slack_bot_token
        Config.SLACK_APP_TOKEN = payload.slack_app_token
        Config.SLACK_CHANNEL_ID = payload.slack_channel
        
        # Attempt to restart/reinitialize Slack bot client
        if Config.is_slack_configured():
            try:
                from slack_sdk import WebClient
                from slack_sdk.socket_mode import SocketModeClient
                slack_bot.slack_web_client = WebClient(token=Config.SLACK_BOT_TOKEN)
                slack_bot.slack_socket_client = SocketModeClient(
                    app_token=Config.SLACK_APP_TOKEN,
                    web_client=slack_bot.slack_web_client
                )
                slack_bot.start_slack_socket_bot()
            except Exception as se:
                print(f"Error re-initializing Slack Bot client: {se}")
                
        if Config.is_gemini_configured():
            genai.configure(api_key=Config.GEMINI_API_KEY)
            
        return {"message": "Settings updated successfully. Real-time config reloaded."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save settings: {str(e)}")

# --- Simulation APIs (Sandbox Mode) ---

@app.post("/api/simulate/upload")
def simulate_cv_upload(name: str = Body(..., embed=True)):
    """
    Creates a mock CV file in the watched folder to trigger the PDF watchdog.
    """
    cv_dir = Config.CV_DIR
    if not os.path.exists(cv_dir):
        os.makedirs(cv_dir)
        
    filename = f"{name.lower().replace(' ', '_')}_cv.pdf"
    filepath = os.path.join(cv_dir, filename)
    
    # We will copy a dummy pdf page or write simple contents.
    # To trigger our pypdf Reader successfully, we write a simple PDF structure or copy it.
    # Let's generate a minimal PDF layout that pypdf can read text from.
    # Alternatively, we write a basic PDF with candidate details.
    
    pdf_text = f"""%PDF-1.4
1 0 obj < < /Type /Catalog /Pages 2 0 R > > endobj
2 0 obj < < /Type /Pages /Kids [ 3 0 R ] /Count 1 > > endobj
3 0 obj < < /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Contents 4 0 R /Resources < < /Font < /F1 5 0 R > > > > endobj
4 0 obj < < /Length 200 > > stream
BT
/F1 12 Tf
72 712 Td
({name}) Tj
0 -18 Td
(Email: {name.lower().replace(' ', '.')}@example.com) Tj
0 -18 Td
(Phone: +1-555-8291) Tj
0 -36 Td
(Professional Summary:) Tj
0 -18 Td
(Experienced Senior Node.js and React fullstack engineer. Developed high-availability database applications using Postgres and Redis.) Tj
0 -18 Td
(Skills: Node.js, React, TypeScript, PostgreSQL, Docker, Git, HTML, CSS.) Tj
ET
endstream
endobj
5 0 obj < < /Type /Font /Subtype /Type1 /BaseFont /Helvetica > > endobj
xref
0 6
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000120 00000 n 
0000000273 00000 n 
0000000523 00000 n 
trailer < < /Size 6 /Root 1 0 R > >
%%EOF"""

    try:
        with open(filepath, "w", encoding="latin1") as f:
            f.write(pdf_text)
            
        print(f"[Simulate Upload] Mock CV created: {filename}")
        
        # Execute processing thread immediately to speed up UI visual update
        # (Since watchdog might not fire instantly in container mount folders)
        threading.Thread(target=cv_scanner.process_cv_file, args=(filepath,)).start()
        
        return {"message": f"Simulation file created: {filename}. Processing started."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate mock PDF: {str(e)}")

@app.post("/api/simulate/slack-feedback")
def simulate_slack_feedback(payload: dict = Body(...)):
    """
    Simulates receiving interviewer feedback from Slack
    """
    text = payload.get("text", "")
    user = payload.get("user", "U_SIMULATOR")
    channel = payload.get("channel", "C_SIMULATOR")
    
    if not text:
        raise HTTPException(status_code=400, detail="Missing message text")
        
    # Execute feedback parsing pipeline asynchronously
    threading.Thread(target=slack_bot.process_slack_feedback, args=(text, user, channel)).start()
    return {"message": "Slack message simulation event triggered in background."}

# Mount static folder for dashboard Web UI
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    # Make sure cvs folder exists
    if not os.path.exists(Config.CV_DIR):
        os.makedirs(Config.CV_DIR)
        
    print(f"Starting server on port {Config.PORT}...")
    uvicorn.run("main:app", host="0.0.0.0", port=Config.PORT, reload=True)
