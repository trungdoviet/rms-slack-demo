import os
import time
import threading
from pypdf import PdfReader
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from config import Config
import database
import llm_engine

# We will import slack_bot dynamically inside the functions to avoid circular imports
# since slack_bot might import database and trigger config loads.

class CVHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        
        filepath = event.src_path
        ext = os.path.splitext(filepath)[1].lower()
        if ext == '.pdf':
            print(f"New CV detected: {filepath}. Processing...")
            # Run in a separate thread to prevent blocking filesystem listener
            threading.Thread(target=process_cv_file, args=(filepath,)).start()

def process_cv_file(filepath: str):
    time.sleep(1) # Give the file a second to copy completely
    
    filename = os.path.basename(filepath)
    conn = database.get_db_connection()
    
    # Check if candidate CV already processed
    existing = conn.execute("SELECT id FROM candidates WHERE cv_path = ?", (filepath,)).fetchone()
    if existing:
        conn.close()
        print(f"CV already processed: {filename}")
        return
    conn.close()

    try:
        print(f"Reading text from PDF: {filename}...")
        reader = PdfReader(filepath)
        cv_text = ""
        for page in reader.pages:
            text = page.extract_text()
            if text:
                cv_text += text + "\n"
        
        if not cv_text.strip():
            print(f"Warning: Extracted empty text from PDF: {filename}")
            cv_text = f"Candidate Profile from filename {filename}"

        print(f"Running LLM screening on CV: {filename}...")
        evaluation = llm_engine.screen_cv(cv_text)
        
        # Save to database
        candidate_id = database.insert_candidate(
            name=evaluation["name"],
            email=evaluation["email"],
            phone=evaluation["phone"],
            fit_score=evaluation["fit_score"],
            status="Screened",
            cv_path=filepath,
            raw_summary=evaluation["raw_summary"],
            matched_skills=evaluation["matched_skills"],
            missing_skills=evaluation["missing_skills"]
        )
        print(f"Candidate {evaluation['name']} successfully parsed and saved with ID {candidate_id}.")
        
        # Dispatch Slack Notification Card
        try:
            import slack_bot
            slack_bot.notify_new_candidate(candidate_id, evaluation)
        except Exception as se:
            print(f"Slack Notification Error: {se}")
            
    except Exception as e:
        print(f"Error processing CV file {filepath}: {e}")

def scan_existing_cvs():
    cv_dir = Config.CV_DIR
    if not os.path.exists(cv_dir):
        os.makedirs(cv_dir)
        print(f"Created watch directory: {cv_dir}")
        return
        
    print(f"Scanning directory {cv_dir} for existing unprocessed CVs...")
    for filename in os.listdir(cv_dir):
        if filename.lower().endswith('.pdf'):
            filepath = os.path.join(cv_dir, filename)
            process_cv_file(filepath)

def start_watching_cvs():
    cv_dir = Config.CV_DIR
    if not os.path.exists(cv_dir):
        os.makedirs(cv_dir)
        
    event_handler = CVHandler()
    observer = Observer()
    observer.schedule(event_handler, path=cv_dir, recursive=False)
    observer.start()
    print(f"Watching directory {cv_dir} for new PDF CVs...")
    
    # Keep observer running in background
    def run_observer():
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
        observer.join()
        
    threading.Thread(target=run_observer, daemon=True).start()
