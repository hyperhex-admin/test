import re
import argparse
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote, urljoin

SKILL_KEYWORDS = [
    "python", "java", "javascript", "typescript", "react", "angular", "vue",
    "node", "django", "flask", "fastapi", "spring", "hibernate", "sql", "mysql",
    "postgresql", "mongodb", "redis", "docker", "kubernetes", "aws", "azure",
    "gcp", "linux", "git", "ci/cd", "jenkins", "terraform", "graphql", "rest",
    "api", "microservices", "agile", "scrum", "machine learning", "deep learning",
    "data science", "pandas", "numpy", "tensorflow", "pytorch", "html", "css",
    "bootstrap", "tailwind", "jquery", "express", "flutter", "react native",
    "ios", "android", "swift", "kotlin", "firebase", "mongo", "cassandra",
    "elasticsearch", "kafka", "spark", "hadoop", "hive", "tableau", "power bi",
    "excel", "communication", "leadership", "project management"
]


def extract_text_from_resume(file_path):
    if file_path.endswith(".pdf"):
        try:
            import PyPDF2
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                text = "".join(page.extract_text() for page in reader.pages)
                return text
        except ImportError:
            print("PyPDF2 not installed. Install with: pip install PyPDF2")
            return None
    elif file_path.endswith((".txt", ".md")):
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    else:
        print("Unsupported file format. Use PDF, TXT, or MD.")
        return None


def extract_skills(text):
    text_lower = text.lower()
    found_skills = set()
    for skill in SKILL_KEYWORDS:
        if skill in text_lower:
            found_skills.add(skill)
    return list(found_skills)


def search_hirist_jobs(skills, max_pages=3):
    base_url = "https://www.hirist.tech"
    jobs = []
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    for skill in skills[:5]:
        for page in range(1, max_pages + 1):
            search_url = f"{base_url}/k/{quote(skill)}-jobs?page={page}"
            try:
                response = requests.get(search_url, headers=headers, timeout=10)
                if response.status_code != 200:
                    continue
                    
                soup = BeautifulSoup(response.text, "html.parser")
                
                job_cards = soup.find_all("a", href=re.compile(r"^/j/"))
                
                for card in job_cards[:10]:
                    job_url = urljoin(base_url, card.get("href", ""))
                    title_elem = card.find("h3") or card.find("div", class_="title")
                    company_elem = card.find("span", class_="company") or card.find("div", class_="company")
                    
                    title = title_elem.get_text(strip=True) if title_elem else "N/A"
                    company = company_elem.get_text(strip=True) if company_elem else "N/A"
                    
                    if job_url and job_url not in [j["url"] for j in jobs]:
                        jobs.append({
                            "url": job_url,
                            "title": title,
                            "company": company,
                            "match_skill": skill
                        })
                        
            except Exception as e:
                print(f"Error fetching {search_url}: {e}")
                continue
                
    return jobs


def main():
    parser = argparse.ArgumentParser(description="Find relevant jobs from hirist.tech based on your resume")
    parser.add_argument("resume", help="Path to your resume (PDF, TXT, or MD)")
    parser.add_argument("--max-pages", type=int, default=3, help="Max pages to search per skill")
    args = parser.parse_args()
    
    print(f"Parsing resume: {args.resume}")
    text = extract_text_from_resume(args.resume)
    
    if not text:
        print("Failed to extract text from resume")
        return
        
    skills = extract_skills(text)
    if not skills:
        print("No recognized skills found in resume")
        return
        
    print(f"Found skills: {', '.join(skills)}")
    print(f"\nSearching hirist.tech for jobs...")
    
    jobs = search_hirist_jobs(skills, args.max_pages)
    
    print(f"\nFound {len(jobs)} relevant job postings:")
    print("-" * 80)
    
    for i, job in enumerate(jobs, 1):
        print(f"{i}. {job['title']}")
        print(f"   Company: {job['company']}")
        print(f"   Matched skill: {job['match_skill']}")
        print(f"   URL: {job['url']}")
        print()


if __name__ == "__main__":
    main()
