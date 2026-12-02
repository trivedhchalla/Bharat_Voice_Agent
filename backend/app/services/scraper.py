import httpx
from bs4 import BeautifulSoup
from app.core.database import schemes_collection
import datetime
import json
import re

# High-quality seed data as a robust local backup
SEED_SCHEMES = [
    {
        "id": "pm_kisan_2026",
        "title": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        "description": "An initiative by the Government of India that provides up to ₹6,000 per year in three equal installments to small and marginal farmer families.",
        "eligibility_criteria": {
            "occupation": ["Farmer", "Agriculture"],
            "annual_income_limit": 200000,
            "caste_category": ["All"],
            "state": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "₹6,000 per year, paid in three equal installments of ₹2,000 directly into the bank accounts of the farmers.",
        "required_documents": ["Aadhaar Card", "Landholding Papers", "Bank Account Details", "Mobile Number"],
        "application_deadline": "Open Year-Round",
        "source_url": "https://pmkisan.gov.in/"
    },
    {
        "id": "post_matric_sc_2026",
        "title": "Post Matric Scholarship Scheme for SC Students",
        "description": "A centrally sponsored scheme that provides financial assistance to Scheduled Caste students studying at post-matriculation or post-secondary stages.",
        "eligibility_criteria": {
            "education": ["11th", "12th", "Undergraduate", "Postgraduate", "Diploma", "JEE"],
            "caste_category": ["SC"],
            "annual_income_limit": 250000,
            "state": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "100% compulsory non-refundable fees reimbursement and a monthly maintenance allowance up to ₹1,200 depending on the course group.",
        "required_documents": ["Caste Certificate", "Income Certificate", "Aadhaar Card", "Previous Class Marksheet", "Fee Receipt", "Bank Passbook"],
        "application_deadline": "31st December 2026",
        "source_url": "https://scholarships.gov.in/"
    },
    {
        "id": "up_post_matric_obc_2026",
        "title": "Uttar Pradesh Post Matric Scholarship for OBC Students",
        "description": "Scholarship and fee reimbursement scheme by the Government of Uttar Pradesh for Other Backward Classes (OBC) students pursuing higher education, engineering, or competitive exam preparation (like JEE).",
        "eligibility_criteria": {
            "state": ["Uttar Pradesh", "UP"],
            "caste_category": ["OBC", "Other Backward Classes"],
            "annual_income_limit": 200000,
            "education": ["11th", "12th", "Undergraduate", "Postgraduate", "JEE", "Engineering"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Complete tuition fee reimbursement and a monthly maintenance allowance up to ₹1,000.",
        "required_documents": ["UP Domicile Certificate", "OBC Caste Certificate", "Income Certificate", "Aadhaar Card", "Fee Receipt", "College ID"],
        "application_deadline": "30th November 2026",
        "source_url": "https://scholarship.up.gov.in/"
    },
    {
        "id": "national_handicapped_finance_2026",
        "title": "National Scholarship for Students with Disabilities",
        "description": "Financial assistance for students with physical disabilities (40% or more) to pursue professional or technical courses.",
        "eligibility_criteria": {
            "disability_status": ["Handicapped", "Disabled", "Physically Handicapped", "Yes"],
            "annual_income_limit": 300000,
            "education": ["Undergraduate", "Postgraduate", "Diploma", "JEE", "Engineering"],
            "caste_category": ["All"],
            "state": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Reimbursement of tuition fees up to ₹50,000 per year and maintenance allowance of ₹2,500/month.",
        "required_documents": ["Disability Certificate", "Aadhaar Card", "Income Certificate", "Marksheet of qualifying exam"],
        "application_deadline": "31st October 2026",
        "source_url": "https://www.nhfdc.nic.in/"
    },
    {
        "id": "telangana_rythu_bandhu_2026",
        "title": "Telangana Rythu Bandhu Scheme",
        "description": "A welfare program to support farmer's investment for two crops a year by the Government of Telangana.",
        "eligibility_criteria": {
            "occupation": ["Farmer", "Agriculture"],
            "state": ["Telangana"],
            "caste_category": ["All"],
            "annual_income_limit": 500000,
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Financial support of ₹5,000 per acre per season to purchase inputs like seeds, fertilizers, and pesticides.",
        "required_documents": ["Pattadar Passbook", "Aadhaar Card", "Bank Account Details"],
        "application_deadline": "Open Seasonal",
        "source_url": "https://rythubandhu.telangana.gov.in/"
    },
    {
        "id": "karnataka_vidyasiri_2026",
        "title": "Karnataka Vidyasiri Scholarship (Food & Accommodation)",
        "description": "Welfare scheme by the Government of Karnataka offering financial aid to backward classes (OBC) and SC/ST students studying in post-matric courses.",
        "eligibility_criteria": {
            "state": ["Karnataka"],
            "caste_category": ["OBC", "SC", "ST"],
            "annual_income_limit": 250000,
            "education": ["Undergraduate", "Postgraduate", "Diploma", "B.Tech"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "₹1,500 per month for food and accommodation assistance for 10 months.",
        "required_documents": ["Karnataka Domicile Certificate", "Caste Certificate", "Income Certificate", "Marksheet", "College Admission Proof"],
        "application_deadline": "31st October 2026",
        "source_url": "https://ssp.postmatric.karnataka.gov.in/"
    },
    {
        "id": "ap_amma_vodi_2026",
        "title": "Andhra Pradesh Jagananna Amma Vodi",
        "description": "Financial assistance program by the Government of Andhra Pradesh for mothers or guardians from low-income families to support their children's school education.",
        "eligibility_criteria": {
            "state": ["Andhra Pradesh"],
            "annual_income_limit": 150000,
            "education": ["1st to 12th", "Secondary", "11th", "12th"],
            "caste_category": ["All"],
            "gender": ["Female", "Male"]
        },
        "benefits": "Annual financial assistance of ₹15,000 deposited directly into the mother's verified bank account.",
        "required_documents": ["Aadhaar Card of Child & Mother", "Ration Card (White)", "School ID/Proof of Study", "Bank Account Passbook"],
        "application_deadline": "30th June 2026",
        "source_url": "https://jaganannaammavodi.ap.gov.in/"
    },
    {
        "id": "national_merit_scholarship_2026",
        "title": "National Means-Cum-Merit Scholarship Scheme (NMMSS)",
        "description": "Central government scholarship to award scholarships to meritorious students of economically weaker sections to arrest their drop-out at class VIII.",
        "eligibility_criteria": {
            "education": ["9th", "10th", "11th", "12th", "Secondary"],
            "annual_income_limit": 350000,
            "state": ["All"],
            "caste_category": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Scholarship of ₹12,000 per annum (₹1,000 per month) to selected students studying in state government/aided schools.",
        "required_documents": ["Class 8 Marksheet", "Income Certificate", "Caste Certificate (if applicable)", "Aadhaar Card", "School Verification Certificate"],
        "application_deadline": "15th November 2026",
        "source_url": "https://scholarships.gov.in/"
    },
    {
        "id": "pm_shram_yogi_2026",
        "title": "Pradhan Mantri Shram Yogi Maan-dhan (PM-SYM)",
        "description": "A voluntary and contributory pension scheme for unorganised workers like street vendors, mid-day meal workers, brick kiln workers, ragpickers, and domestic workers.",
        "eligibility_criteria": {
            "occupation": ["Unorganised Worker", "Labourer", "Driver", "Domestic Worker", "Street Vendor"],
            "annual_income_limit": 180000,
            "state": ["All"],
            "caste_category": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Assured minimum monthly pension of ₹3,000 after attaining the age of 60 years.",
        "required_documents": ["Aadhaar Card", "Savings Bank Account / Jan Dhan Account with IFSC", "Mobile Number"],
        "application_deadline": "Open Year-Round",
        "source_url": "https://maandhan.in/"
    },
    {
        "id": "lic_hfl_vidyadhan_2026",
        "title": "LIC HFL Vidyadhan Scholarship",
        "description": "A CSR initiative by LIC Housing Finance Limited to support education of unprivileged students from Class 11 to Post-Graduation.",
        "eligibility_criteria": {
            "education": ["11th", "12th", "Undergraduate", "Postgraduate"],
            "annual_income_limit": 360000,
            "caste_category": ["All"],
            "state": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Up to ₹20,000 per year for 2 years depending on the level of study.",
        "required_documents": ["Previous marksheet", "Income certificate", "Aadhaar Card"],
        "application_deadline": "30th September 2026",
        "source_url": "https://www.buddy4study.com/scholarship/lic-hfl-vidyadhan-scholarship"
    },
    {
        "id": "sbi_asha_scholarship_2026",
        "title": "SBI Asha Scholarship Program",
        "description": "Under the CSR initiative of SBI Foundation, this scholarship provides financial support to meritorious students from low-income families.",
        "eligibility_criteria": {
            "education": ["6th to 12th", "Undergraduate", "Postgraduate", "MBA"],
            "annual_income_limit": 300000,
            "caste_category": ["All"],
            "state": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Financial assistance ranging from ₹15,000 to ₹50,000 for one academic year.",
        "required_documents": ["Marksheet of previous academic year", "Government-issued identity proof (Aadhaar Card)", "Current year admission proof", "Bank account details of applicant", "Income proof"],
        "application_deadline": "30th November 2026",
        "source_url": "https://www.buddy4study.com/scholarship/sbi-asha-scholarship-program"
    },
    {
        "id": "keep_india_smiling_2026",
        "title": "Keep India Smiling Foundational Scholarship",
        "description": "Colgate-Palmolive (India) offers this scholarship to deserving and meritorious students who may lack resources to pursue their dreams.",
        "eligibility_criteria": {
            "education": ["11th", "Undergraduate", "Diploma", "B.Tech", "BDS"],
            "annual_income_limit": 500000,
            "caste_category": ["All"],
            "state": ["All"],
            "gender": ["Male", "Female", "Other"]
        },
        "benefits": "Financial support up to ₹30,000 per year for 4 years of study.",
        "required_documents": ["Passport size photograph", "Aadhaar Card", "Income Certificate", "Class 10 Marksheet", "Admission Letter"],
        "application_deadline": "31st December 2026",
        "source_url": "https://www.buddy4study.com/scholarship/keep-india-smiling-foundational-scholarship-programme"
    }
]

async def scrape_buddy_for_study():
    """
    Performs real live web scraping of active scholarships listed on Buddy4Study's main page
    using Selenium to bypass React client-side rendering.
    """
    url = "https://www.buddy4study.com/scholarships"
    scraped_data = []
    print("Connecting to Buddy4Study.com for scraping using Selenium...")
    
    try:
        import asyncio
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
        from bs4 import BeautifulSoup
        import re
        import time
        
        def run_scraper():
            options = Options()
            options.add_argument("--headless")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            
            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            driver.get(url)
            time.sleep(5)  # Wait for JS and Cloudflare to settle
            
            html = driver.page_source
            driver.quit()
            return html
            
        html = await asyncio.to_thread(run_scraper)
        print("Selenium fetched HTML successfully. Parsing...")
        soup = BeautifulSoup(html, "html.parser")
        
        # Look for headings which usually contain scholarship titles
        for item in soup.find_all(["h3", "h4"]):
            title = item.get_text(strip=True)
            if "scholarship" in title.lower() or "fellowship" in title.lower() or "program" in title.lower():
                parent = item.find_parent("div")
                desc = "Active scholarship program."
                if parent:
                    p_tag = parent.find("p")
                    if p_tag: desc = p_tag.get_text(strip=True)
                    
                # Basic dedup
                if any(s["title"] == title for s in scraped_data):
                    continue
                    
                scraped_data.append({
                    "title": title,
                    "description": desc,
                    "eligibility_criteria": {
                        "education": ["Undergraduate", "Postgraduate", "11th", "12th", "Secondary"],
                        "annual_income_limit": 300000,
                        "caste_category": ["All"],
                        "state": ["All"],
                        "gender": ["Male", "Female", "Other"]
                    },
                    "benefits": "Financial assistance as per official guidelines.",
                    "required_documents": ["Previous class marksheet", "Income certificate", "Aadhaar Card"],
                    "application_deadline": "Check Portal",
                    "source_url": url
                })
        
        print(f"Scraped {len(scraped_data)} scholarships from Buddy4Study via Selenium.")
    except Exception as e:
        print(f"Selenium scraper error: {e}. Defaulting to pre-seeded backup list.")
        
    return scraped_data

async def seed_all_schemes():
    """
    Combines the static seed catalog and any live scraped scholarships from Buddy4Study,
    upserting them into MongoDB.
    """
    # 1. Start with backup list
    all_schemes = list(SEED_SCHEMES)
    
    # 2. Scrape live data
    scraped = await scrape_buddy_for_study()
    for s in scraped:
        # Avoid duplicate titles
        if not any(x["title"].lower() == s["title"].lower() for x in all_schemes):
            slug = re.sub(r'[^a-z0-9_]', '', s["title"].lower().replace(" ", "_"))[:50]
            s["id"] = f"scraped_{slug}"
            all_schemes.append(s)
            
    # 3. Upsert into MongoDB
    inserted = 0
    for scheme in all_schemes:
        result = await schemes_collection.update_one(
            {"title": scheme["title"]},
            {"$set": {
                **scheme,
                "updated_at": datetime.datetime.utcnow()
            }},
            upsert=True
        )
        if result.upserted_id or result.modified_count > 0:
            inserted += 1
            
    print(f"Database sync complete: Loaded {len(all_schemes)} total schemes.")
    return len(all_schemes)
