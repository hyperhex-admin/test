import asyncio
import re
import json
import argparse
from playwright.async_api import async_playwright

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


async def setup_stealth_browser(playwright):
    browser = await playwright.chromium.launch(
        headless=False,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
        ]
    )
    
    context = await browser.new_context(
        user_agent=USER_AGENTS[0],
        viewport={"width": 1920, "height": 1080},
        locale="en-US",
    )
    
    await context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5]
        });
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en']
        });
        window.chrome = {};
    """)
    
    return browser, context


async def search_glassdoor_company(page, company_name):
    search_url = f"https://www.glassdoor.com/reviews/{company_name.replace(' ', '-')}-reviews-E{company_name[:3].upper()}0000.htm"
    
    await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
    await asyncio.sleep(3)
    
    try:
        await page.wait_for_selector(".css-16uvmpc", timeout=10000)
    except:
        pass
    
    data = await page.evaluate("""
        () => {
            const result = {};
            
            const ratingEl = document.querySelector('.css-16uvmpc, .rating', .review-summary-rating);
            result.rating = ratingEl ? ratingEl.textContent.trim() : null;
            
            const titleEl = document.querySelector('h1, .employer-short-name');
            result.companyName = titleEl ? titleEl.textContent.trim() : null;
            
            const salaryEls = document.querySelectorAll('[salary], .salary-data');
            result.salaries = Array.from(salaryEls).map(el => el.textContent.trim());
            
            return result;
        }
    """)
    
    return data


async def search_ambitionbox(page, company_name):
    search_url = f"https://www.ambitionbox.com/reviews/{company_name.lower().replace(' ', '-')}-reviews"
    
    await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
    await asyncio.sleep(3)
    
    try:
        await page.wait_for_selector(".review-card, .company-rating", timeout=10000)
    except:
        pass
    
    data = await page.evaluate("""
        () => {
            const result = {};
            
            const ratingEl = document.querySelector('.average-rating, .company-rating span, [class*="rating"]');
            result.rating = ratingEl ? ratingEl.textContent.trim() : null;
            
            const titleEl = document.querySelector('h1, .company-name');
            result.companyName = titleEl ? titleEl.textContent.trim() : null;
            
            const salaryEls = document.querySelectorAll('[salary], .salary, .salary-range');
            result.salaries = Array.from(salaryEls).map(el => el.textContent.trim());
            
            const reviewsEl = document.querySelector('.total-reviews, .reviews-count');
            result.reviewsCount = reviewsEl ? reviewsEl.textContent.trim() : null;
            
            return result;
        }
    """)
    
    return data


async def search_hirist_company(page, company_name):
    search_url = f"https://www.hirist.tech/c/{company_name.lower().replace(' ', '-')}-jobs"
    
    await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
    await asyncio.sleep(3)
    
    data = await page.evaluate("""
        () => {
            const result = {};
            
            const ratingEl = document.querySelector('.rating, [class*="ambition"]');
            result.rating = ratingEl ? ratingEl.textContent.trim() : null;
            
            const titleEl = document.querySelector('h1, .company-name');
            result.companyName = titleEl ? titleEl.textContent.trim() : null;
            
            return result;
        }
    """)
    
    return data


async def get_salary_data(company_name, platforms=["glassdoor", "ambitionbox"]):
    async with async_playwright() as playwright:
        browser, context = await setup_stealth_browser(playwright)
        
        results = {}
        
        try:
            page = await context.new_page()
            
            if "glassdoor" in platforms:
                print(f"Searching Glassdoor for {company_name}...")
                results["glassdoor"] = await search_glassdoor_company(page, company_name)
                
            if "ambitionbox" in platforms:
                print(f"Searching AmbitionBox for {company_name}...")
                results["ambitionbox"] = await search_ambitionbox(page, company_name)
                
            if "hirist" in platforms:
                print(f"Searching hirist for {company_name}...")
                results["hirist"] = await search_hirist_company(page, company_name)
                
        finally:
            await browser.close()
        
        return results


async def get_salary_from_job_page(page, job_url):
    await page.goto(job_url, wait_until="domcontentloaded", timeout=15000)
    await asyncio.sleep(2)
    
    data = await page.evaluate("""
        () => {
            const result = {};
            
            const salaryEl = document.querySelector('[salary], .salary, .salary-range, .jd-salary');
            result.salary = salaryEl ? salaryEl.textContent.trim() : null;
            
            const companyEl = document.querySelector('.company, .company-name, [class*="company"]');
            result.company = companyEl ? companyEl.textContent.trim() : null;
            
            return result;
        }
    """)
    
    return data


async def main():
    parser = argparse.ArgumentParser(description="Scrape salary data from company reviews")
    parser.add_argument("company", help="Company name to search")
    parser.add_argument("--platforms", nargs="+", default=["glassdoor", "ambitionbox"],
                        choices=["glassdoor", "ambitionbox", "hirist"],
                        help="Platforms to search")
    args = parser.parse_args()
    
    print(f"Searching for salary data: {args.company}")
    results = await get_salary_data(args.company, args.platforms)
    
    print("\n" + "="*50)
    print("RESULTS")
    print("="*50)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
