#!/usr/bin/env python3
import os
import json
import random
import asyncio
import argparse
from urllib.parse import quote
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright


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
]


def load_skills_from_file(file_path: str) -> list[str]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Skills file not found: {file_path}")
    content = path.read_text(encoding="utf-8")
    skills = [s.strip().lower() for s in content.split(",") if s.strip()]
    return skills


def extract_skills_from_resume(file_path: str) -> Optional[list[str]]:
    if file_path.endswith(".pdf"):
        try:
            import PyPDF2
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                text = "".join(page.extract_text() or "" for page in reader.pages)
        except ImportError:
            print("PyPDF2 not installed")
            return None
    elif file_path.endswith((".txt", ".md")):
        text = Path(file_path).read_text(encoding="utf-8")
    else:
        print("Unsupported file format")
        return None

    text_lower = text.lower()
    found = [s for s in SKILL_KEYWORDS if s in text_lower]
    return found


def random_delay(min_sec: float = 2, max_sec: float = 6):
    delay = random.uniform(min_sec, max_sec)
    print(f"  Waiting {delay:.1f}s...")
    return delay


async def search_hirist_jobs_async(page, skills: list[str], max_pages: int = 3) -> list[dict]:
    jobs = []
    seen_urls = set()
    
    for skill in skills[:5]:
        for page_num in range(1, max_pages + 1):
            url = f"https://www.hirist.tech/k/{quote(skill)}-jobs?page={page_num}"
            print(f"  Loading {url}")
            
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                await asyncio.sleep(random.randint(4, 8))
                
                # Use locator API instead of evaluate
                job_links = page.locator('a[href*="/j/"]')
                count = await job_links.count()
                
                for i in range(min(count, 15)):
                    try:
                        link = job_links.nth(i)
                        href = await link.get_attribute("href")
                        if href and href.startswith("/j/"):
                            href = "https://www.hirist.tech" + href
                        text = (await link.inner_text()).strip()
                        
                        # Parse job info - format is "Company - Title" on first line
                        lines = [l.strip() for l in text.split("\n") if l.strip()]
                        first_line = lines[0] if lines else ""
                        
                        # Split "Company - Title" format
                        if " - " in first_line:
                            company, title = first_line.split(" - ", 1)
                        else:
                            company = "N/A"
                            title = first_line
                        
                        if href and href not in seen_urls:
                            seen_urls.add(href)
                            jobs.append({
                                "url": href,
                                "title": title.strip()[:100],
                                "company": company.strip()[:50],
                                "skill": skill,
                                "source": "hirist"
                            })
                    except Exception:
                        continue
                
                await asyncio.sleep(random_delay(3, 6))
                
            except Exception as e:
                print(f"    Error: {e}")
                continue
                
    return jobs


async def search_indeed_jobs_async(page, skills: list[str], max_pages: int = 2) -> list[dict]:
    jobs = []
    seen_urls = set()
    
    for skill in skills[:3]:
        for start in range(0, max_pages * 10, 10):
            url = f"https://www.indeed.com/jobs?q={quote(skill)}&start={start}"
            print(f"  Loading {url}")
            
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                await asyncio.sleep(random.randint(3, 6))
                
                # Indeed uses different selectors
                job_cards = page.locator('.job-card, .jobsearch-ResultsList > li')
                card_count = await job_cards.count()
                
                for i in range(min(card_count, 10)):
                    try:
                        card = job_cards.nth(i)
                        link = card.locator('a').first
                        href = await link.get_attribute("href")
                        if not href:
                            continue
                        if not href.startswith("http"):
                            href = "https://www.indeed.com" + href
                        
                        title_el = card.locator('.jobTitle, h2').first
                        title = (await title_el.inner_text()).strip() if await title_el.count() > 0 else "N/A"
                        
                        company_el = card.locator('.companyName, .company').first
                        company = (await company_el.inner_text()).strip() if await company_el.count() > 0 else "N/A"
                        
                        if href and href not in seen_urls:
                            seen_urls.add(href)
                            jobs.append({
                                "url": href,
                                "title": title[:100],
                                "company": company[:50],
                                "skill": skill,
                                "source": "indeed"
                            })
                    except Exception:
                        continue
                
                await asyncio.sleep(random_delay(3, 6))
                
            except Exception as e:
                print(f"    Error: {e}")
                continue
                
    return jobs


async def search_jobs_with_playwright(skills: list[str], sources: list[str], max_pages: int = 3) -> list[dict]:
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]
    
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
        )
        
        context = await browser.new_context(
            user_agent=random.choice(user_agents),
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
        )
        
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
            window.chrome = {};
        """)
        
        page = await context.new_page()
        
        all_jobs = []
        
        if "hirist" in sources:
            print(f"\nSearching hirist.tech for: {', '.join(skills[:5])}")
            hirist_jobs = await search_hirist_jobs_async(page, skills, max_pages)
            print(f"  Found {len(hirist_jobs)} jobs")
            all_jobs.extend(hirist_jobs)
        
        if "indeed" in sources:
            print(f"\nSearching Indeed for: {', '.join(skills[:3])}")
            indeed_jobs = await search_indeed_jobs_async(page, skills, max_pages=2)
            print(f"  Found {len(indeed_jobs)} jobs")
            all_jobs.extend(indeed_jobs)
        
        await browser.close()
        
        return all_jobs


async def get_salary_data_stealth(company_name: str, headless: bool = True, timeout: int = 15000) -> dict:
    results = {"company": company_name, "glassdoor": None, "ambitionbox": None, "hirist": None}
    
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]
    
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
        )
        
        context = await browser.new_context(
            user_agent=random.choice(user_agents),
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
        )
        
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
            window.chrome = {};
        """)
        
        page = await context.new_page()
        
        # Glassdoor
        try:
            slug = company_name.lower().replace(" ", "-")
            url = f"https://www.glassdoor.com/Salaries/{slug}-salaries-E0000.htm"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await asyncio.sleep(random.randint(3, 6))
            
            # Try to find salary data
            avg_sel = page.locator('[class*="avg"], .css-1wvake4, .salary-est').first
            if await avg_sel.count() > 0:
                results["glassdoor"] = {"average": (await avg_sel.inner_text()).strip()}
            else:
                results["glassdoor"] = {"note": "No salary data found"}
        except Exception as e:
            results["glassdoor"] = {"error": str(e)[:100]}
        
        await asyncio.sleep(random_delay(3, 7))
        
        # Ambitionbox
        try:
            slug = company_name.lower().replace(" ", "-")
            url = f"https://www.ambitionbox.com/salaries/{slug}-salaries"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await asyncio.sleep(random.randint(3, 6))
            
            avg_sel = page.locator('.average-salary, .css-1pnmzwp, [class*="avg"]').first
            if await avg_sel.count() > 0:
                results["ambitionbox"] = {"average": (await avg_sel.inner_text()).strip()}
            else:
                results["ambitionbox"] = {"note": "No salary data found"}
        except Exception as e:
            results["ambitionbox"] = {"error": str(e)[:100]}
        
        await asyncio.sleep(random_delay(2, 5))
        
        # Hirist
        try:
            slug = company_name.lower().replace(" ", "-")
            url = f"https://www.hirist.tech/c/{slug}-jobs"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await asyncio.sleep(random.randint(2, 5))
            
            results["hirist"] = {"note": "Checked company page"}
        except Exception as e:
            results["hirist"] = {"error": str(e)[:100]}
        
        await browser.close()
    
    return results


def print_jobs(jobs: list[dict], title: str = "Found Jobs"):
    print(f"\n{'='*80}")
    print(f"{title}: {len(jobs)} jobs")
    print("="*80)
    
    seen = set()
    for i, job in enumerate(jobs, 1):
        url = job.get("url", "")
        if url in seen:
            continue
        seen.add(url)
        
        print(f"\n{i}. {job.get('title', 'N/A')}")
        print(f"   Company: {job.get('company', 'N/A')}")
        print(f"   Skill: {job.get('skill', 'N/A')}")
        print(f"   Source: {job.get('source', 'N/A')}")
        print(f"   URL: {url}")


def main():
    parser = argparse.ArgumentParser(description="Job search with salary data")
    parser.add_argument("--resume", help="Path to resume file (PDF/TXT/MD)")
    parser.add_argument("--skills", help="Comma-separated skills or path to skills file")
    parser.add_argument("--skills-file", help="File containing skills (one per line or comma-separated)")
    parser.add_argument("--max-pages", type=int, default=3, help="Max pages per skill per source")
    parser.add_argument("--salary", action="store_true", help="Fetch salary data for companies")
    parser.add_argument("--headless", action="store_true", default=True, help="Run browser in headless mode")
    parser.add_argument("--sources", nargs="+", default=["hirist", "indeed"], choices=["hirist", "indeed"],
                        help="Job sources to search")
    parser.add_argument("--output", "-o", help="Output JSON file")
    args = parser.parse_args()
    
    # Get skills
    skills = []
    
    if args.skills:
        if os.path.isfile(args.skills):
            skills = load_skills_from_file(args.skills)
        else:
            skills = [s.strip().lower() for s in args.skills.split(",") if s.strip()]
    
    if args.skills_file:
        skills = load_skills_from_file(args.skills_file)
    
    if args.resume and not skills:
        skills = extract_skills_from_resume(args.resume)
    
    if not skills:
        print("Error: No skills provided. Use --skills, --skills-file, or --resume")
        return
    
    # Dedupe and limit
    skills = list(dict.fromkeys(skills))[:10]
    print(f"Skills: {', '.join(skills)}")
    
    # Search jobs using Playwright
    print(f"\nSearching {', '.join(args.sources)}...")
    all_jobs = asyncio.run(search_jobs_with_playwright(skills, args.sources, args.max_pages))
    
    print_jobs(all_jobs)
    
    # Get unique companies
    companies = list(set(
        j["company"] for j in all_jobs 
        if j.get("company") and j["company"] != "N/A"
    ))[:10]
    
    # Salary data
    salary_data = {}
    if args.salary and companies:
        print("\n" + "="*80)
        print("Fetching salary data (this may take a while...)")
        print("="*80)
        
        for company in companies:
            print(f"\n→ {company}")
            data = asyncio.run(get_salary_data_stealth(company, headless=args.headless))
            salary_data[company] = data
            print(f"   Glassdoor: {data.get('glassdoor', {}).get('average', 'N/A')}")
            print(f"   AmbitionBox: {data.get('ambitionbox', {}).get('average', 'N/A')}")
    
    # Output
    result = {
        "skills": skills,
        "jobs": all_jobs,
        "salaries": salary_data if salary_data else None,
    }
    
    if args.output:
        Path(args.output).write_text(json.dumps(result, indent=2))
        print(f"\nOutput saved to: {args.output}")
    
    return result


if __name__ == "__main__":
    main()
