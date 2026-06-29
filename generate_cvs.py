import os

# Helper function to generate a minimal valid PDF with candidate details
def create_mock_pdf(filename, name, email, phone, summary, skills_list):
    skills_str = ", ".join(skills_list)
    
    pdf_text = f"""%PDF-1.4
1 0 obj < < /Type /Catalog /Pages 2 0 R > > endobj
2 0 obj < < /Type /Pages /Kids [ 3 0 R ] /Count 1 > > endobj
3 0 obj < < /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Contents 4 0 R /Resources < < /Font < /F1 5 0 R > > > > endobj
4 0 obj < < /Length 300 > > stream
BT
/F1 12 Tf
72 712 Td
({name}) Tj
0 -18 Td
(Email: {email}) Tj
0 -18 Td
(Phone: {phone}) Tj
0 -36 Td
(Professional Summary:) Tj
0 -18 Td
({summary}) Tj
0 -36 Td
(Skills: {skills_str}) Tj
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
0000000623 00000 n 
trailer < < /Size 6 /Root 1 0 R > >
%%EOF"""

    with open(filename, "wb") as f:
        f.write(pdf_text.encode("latin1"))
    print(f"Generated: {os.path.basename(filename)}")

def main():
    # Write directly to the cv_uploads folder so it is picked up by watchdog
    target_dir = "./cv_uploads"
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)
        
    candidates = [
        {
            "name": "Sarah Connor",
            "email": "sarah.connor@example.com",
            "phone": "+1-555-9011",
            "summary": "DevOps Engineer with 4 years experience building CI/CD pipelines, automating infrastructure, and handling AWS cloud deployments.",
            "skills": ["AWS", "Terraform", "Kubernetes", "Docker", "Git", "Jenkins", "Bash"]
        },
        {
            "name": "David Chen",
            "email": "david.chen@example.com",
            "phone": "+1-555-8392",
            "summary": "Frontend Developer specializing in React, TypeScript, and state management. Passionate about UX and performance optimizations.",
            "skills": ["React", "TypeScript", "JavaScript", "HTML", "CSS", "Webpack", "Tailwind"]
        },
        {
            "name": "Elena Rostova",
            "email": "elena.rostova@example.com",
            "phone": "+1-555-3841",
            "summary": "Backend Python Developer with 5 years experience creating scalable APIs, relational database schemas, and caching layers.",
            "skills": ["Python", "Django", "Flask", "PostgreSQL", "Redis", "Celery", "REST APIs"]
        },
        {
            "name": "Marcus Aurelius",
            "email": "marcus.aurelius@example.com",
            "phone": "+1-555-1200",
            "summary": "Data Engineer specializing in ETL pipeline automation, big data warehouse structures, and cloud data lakes.",
            "skills": ["Python", "Spark", "SQL", "Snowflake", "Hadoop", "Airflow", "AWS"]
        },
        {
            "name": "Sophia Martinez",
            "email": "sophia.martinez@example.com",
            "phone": "+1-555-9382",
            "summary": "Fullstack Software Engineer with Node.js and Angular expertise. Comfortable handling both interface and server engineering.",
            "skills": ["Node.js", "Express", "Angular", "JavaScript", "MongoDB", "MySQL", "Git"]
        },
        {
            "name": "Kenji Sato",
            "email": "kenji.sato@example.com",
            "phone": "+1-555-0912",
            "summary": "Cybersecurity Analyst specializing in penetration testing, vulnerability assessment, and securing network interfaces.",
            "skills": ["Penetration Testing", "Wireshark", "Linux", "Python", "Nmap", "Firewalls", "Security"]
        },
        {
            "name": "Emily Watson",
            "email": "emily.watson@example.com",
            "phone": "+1-555-2831",
            "summary": "QA Automation Engineer focused on building test suites, selenium scripting, and continuous integration validations.",
            "skills": ["Selenium", "Cypress", "Python", "QA", "Automated Testing", "Jenkins", "SQL"]
        },
        {
            "name": "Ravi Patel",
            "email": "ravi.patel@example.com",
            "phone": "+1-555-6743",
            "summary": "Cloud Architect with GCP certifications. Experienced in designing highly available multi-region container deployments.",
            "skills": ["GCP", "Google Cloud", "Terraform", "Kubernetes", "Docker", "Python", "Networking"]
        },
        {
            "name": "Chloe Dubois",
            "email": "chloe.dubois@example.com",
            "phone": "+1-555-7281",
            "summary": "UI/UX Developer bridging the gap between product mockups and clean interactive CSS/HTML rendering.",
            "skills": ["Figma", "HTML", "CSS", "Sass", "JavaScript", "UI Design", "Responsive Layouts"]
        },
        {
            "name": "Li Wei",
            "email": "li.wei@example.com",
            "phone": "+1-555-3921",
            "summary": "Machine Learning Scientist experienced in model tuning, deep learning applications, and large dataset classifications.",
            "skills": ["Python", "PyTorch", "TensorFlow", "scikit-learn", "Pandas", "NumPy", "Data Science"]
        }
    ]

    for cand in candidates:
        filename = os.path.join(target_dir, f"{cand['name'].lower().replace(' ', '_')}_cv.pdf")
        create_mock_pdf(
            filename=filename,
            name=cand["name"],
            email=cand["email"],
            phone=cand["phone"],
            summary=cand["summary"],
            skills_list=cand["skills"]
        )
    print("Successfully generated all 10 mock CV PDFs in ./cv_uploads folder.")

if __name__ == "__main__":
    main()
