import sqlite3
import os
import json
from datetime import datetime

DB_FILE = "rms_database.db"

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create candidates table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        fit_score INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Screened',
        cv_path TEXT,
        raw_summary TEXT,
        matched_skills TEXT,
        missing_skills TEXT,
        screening_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Create feedback table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL,
        interviewer_name TEXT NOT NULL,
        verdict TEXT NOT NULL,
        score INTEGER DEFAULT 0,
        comments TEXT,
        slack_user_id TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (candidate_id) REFERENCES candidates(id)
    )
    """)
    
    conn.commit()
    
    # Check if empty, then seed mock data
    cursor.execute("SELECT COUNT(*) as count FROM candidates")
    if cursor.fetchone()["count"] == 0:
        seed_mock_data(conn)
        
    conn.close()

def seed_mock_data(conn):
    cursor = conn.cursor()
    mock_candidates = [
        (
            "Alex Rivera",
            "alex.rivera@example.com",
            "+1-555-0199",
            94,
            "Shortlisted",
            "cvs/alex_rivera_cv.pdf",
            "Strong Senior Full-Stack Developer with 6+ years of experience in Node.js, TypeScript, React, and high-performance Postgres schemas.",
            json.dumps(["Node.js", "TypeScript", "React", "PostgreSQL", "System Design"]),
            json.dumps(["Kubernetes", "AWS CloudFormation"]),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ),
        (
            "Jordan Patel",
            "jordan.patel@example.com",
            "+1-555-0142",
            58,
            "Screened",
            "cvs/jordan_patel_cv.pdf",
            "Backend Systems Engineer with deep expertise in Python, Django, AWS, and Kubernetes, but lacks Node.js and TypeScript frontend experience.",
            json.dumps(["Python", "Django", "PostgreSQL", "Kubernetes", "AWS"]),
            json.dumps(["Node.js", "TypeScript", "React"]),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    ]
    
    cursor.executemany("""
    INSERT INTO candidates (name, email, phone, fit_score, status, cv_path, raw_summary, matched_skills, missing_skills, screening_date)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, mock_candidates)
    
    # Seed mock feedback for Alex Rivera
    cursor.execute("""
    INSERT INTO feedback (candidate_id, interviewer_name, verdict, score, comments, slack_user_id, timestamp)
    VALUES (1, 'Lead Architect (via Slack)', 'HIRE', 90, 'Exceptional coding session. Alex solved the outbox implementation quickly. Solid database locks knowledge.', 'U123456', ?)
    """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
    
    conn.commit()

# --- Database Access Helpers ---

def get_all_candidates():
    conn = get_db_connection()
    candidates = conn.execute("SELECT * FROM candidates ORDER BY fit_score DESC").fetchall()
    conn.close()
    return [dict(c) for c in candidates]

def get_candidate(candidate_id):
    conn = get_db_connection()
    candidate = conn.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
    conn.close()
    return dict(candidate) if candidate else None

def insert_candidate(name, email, phone, fit_score, status, cv_path, raw_summary, matched_skills, missing_skills):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO candidates (name, email, phone, fit_score, status, cv_path, raw_summary, matched_skills, missing_skills)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, email, phone, fit_score, status, cv_path, raw_summary, json.dumps(matched_skills), json.dumps(missing_skills)))
    candidate_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return candidate_id

def update_candidate_status(candidate_id, status):
    conn = get_db_connection()
    conn.execute("UPDATE candidates SET status = ? WHERE id = ?", (status, candidate_id))
    conn.commit()
    conn.close()

def get_candidate_feedback(candidate_id):
    conn = get_db_connection()
    feedbacks = conn.execute("SELECT * FROM feedback WHERE candidate_id = ? ORDER BY timestamp DESC", (candidate_id,)).fetchall()
    conn.close()
    return [dict(f) for f in feedbacks]

def insert_feedback(candidate_id, interviewer_name, verdict, score, comments, slack_user_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO feedback (candidate_id, interviewer_name, verdict, score, comments, slack_user_id)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (candidate_id, interviewer_name, verdict, score, comments, slack_user_id))
    
    # If HIRE, bump up/maintain candidate status or score slightly
    cursor.execute("UPDATE candidates SET status = 'Interviewing' WHERE id = ? AND status = 'Shortlisted'", (candidate_id,))
    
    conn.commit()
    conn.close()
