import time
import threading
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

# Direct registration/application sub-pages for seeded portals
PORTAL_REGISTRATION_REDIRECTS = {
    "pmkisan.gov.in": "https://pmkisan.gov.in/RegistrationFormupdated.aspx",
    "scholarships.gov.in": "https://scholarships.gov.in/fresh/newRegistrationWidget",
    "scholarship.up.gov.in": "https://scholarship.up.gov.in/RegistrationPage.aspx",
    "ssp.postmatric.karnataka.gov.in": "https://ssp.postmatric.karnataka.gov.in/CA/",
    "maandhan.in": "https://maandhan.in/enrolment",
}

# Multilingual matching patterns for profile field names
matching_criteria = {
    "name": [
        "name", "fullname", "first", "last", "applicant", "candidate", "username",
        "नाम", "नाम", "ಹೆಸರು", "పేరు", "பெயர்", "नाव", "નામ", "নাম"
    ],
    "age": [
        "age", "dob", "birth", "date_of_birth",
        "उम्र", "आयु", "ವಯಸ್ಸು", "వయస్సు", "வயது", "वय", "ઉંમર", "বয়স"
    ],
    "gender": [
        "gender", "sex",
        "लिंग", "ಲಿಂಗ", "gender", "பாலினம்", "लिंग", "લિંગ", "লিঙ্গ"
    ],
    "income": [
        "income", "annual", "salary", "family_income",
        "आय", "ಆದಾಯ", "ఆదాయం", "வருமானம்", "उत्पन्न", "આવક", "আয়"
    ],
    "caste": [
        "caste", "category", "social",
        "जाति", "ವರ್ಗ", "कुला", "சாति", "जात", "જ્ઞાતિ", "জাতি"
    ],
    "state": [
        "state", "domicile", "region",
        "राज्य", "ರಾಜ್ಯ", "రాష్ట్రం", "மாநிலம்", "राज्य", "રાજ્ય", "રાજ્ય"
    ],
    "district": [
        "district", "city", "taluk",
        "जिला", "ಜಿಲ್ಲೆ", "జిల్లా", "மாவட்டம்", "जिल्हा", "જિલ્લો", "জেলা"
    ],
    "occupation": [
        "occupation", "profession", "work", "job",
        "व्यवसाय", "ವೃತ್ತಿ", "ఉద్యోగం", "தொழில்", "व्यवसाय", "व्यवसाय", "পেশা"
    ],
    "disability": [
        "disability", "handicap", "pwd",
        "विकलांग", "ವಿಕಲಚೇತನ", "వికలాంగుడు", "மாற்றுத்திறனாளி", "दिव्यांग", "દિવ્યાંગ", "প্রতিবন্ধী"
    ]
}

def do_scan_and_fill(driver, fill_map):
    """
    Scans the active page for form elements and pre-fills them using match maps.
    """
    try:
        # Dismiss common browser alerts if any
        try:
            alert = driver.switch_to.alert
            alert.accept()
            print("Dismissed browser alert.")
        except:
            pass

        # Dismiss modal close buttons
        close_selectors = [
            "button.close", "button.btn-close", ".modal-header .close", 
            "a.close", "[aria-label='Close']", ".popup-close"
        ]
        for selector in close_selectors:
            for close_btn in driver.find_elements(By.CSS_SELECTOR, selector):
                if close_btn.is_displayed():
                    try:
                        close_btn.click()
                        print(f"Dismissed modal with selector: {selector}")
                    except:
                        pass
        
        # Scan all input elements
        inputs = (
            driver.find_elements(By.TAG_NAME, "input") + 
            driver.find_elements(By.TAG_NAME, "select") + 
            driver.find_elements(By.TAG_NAME, "textarea")
        )
        
        for elem in inputs:
            try:
                if not elem.is_displayed() or not elem.is_enabled():
                    continue
                    
                already_filled = elem.get_attribute("data-filled-by-assistant")
                if already_filled == "true":
                    continue
                    
                name_attr = (elem.get_attribute("name") or "").lower()
                id_attr = (elem.get_attribute("id") or "").lower()
                placeholder = (elem.get_attribute("placeholder") or "").lower()
                class_attr = (elem.get_attribute("class") or "").lower()
                aria_label = (elem.get_attribute("aria-label") or "").lower()
                
                combined_text = f"{name_attr} {id_attr} {placeholder} {class_attr} {aria_label}"
                
                matched_key = None
                for key, patterns in matching_criteria.items():
                    if any(p in combined_text for p in patterns):
                        matched_key = key
                        break
                        
                if matched_key:
                    val = fill_map.get(matched_key)
                    if val and str(val).lower() != "not specified":
                        if elem.tag_name in ["input", "textarea"]:
                            input_type = (elem.get_attribute("type") or "text").lower()
                            if input_type in ["checkbox", "radio", "submit", "button", "hidden", "file"]:
                                continue
                                
                            elem.clear()
                            elem.send_keys(str(val))
                            driver.execute_script("arguments[0].setAttribute('data-filled-by-assistant', 'true');", elem)
                            driver.execute_script("arguments[0].style.backgroundColor = '#dcfce7';", elem)
                            print(f"Filled field '{name_attr or id_attr}' with: {val}")
                            
                        elif elem.tag_name == "select":
                            options_list = elem.find_elements(By.TAG_NAME, "option")
                            clicked = False
                            for opt in options_list:
                                if str(val).lower() in opt.text.lower() or str(val).lower() in (opt.get_attribute("value") or "").lower():
                                    opt.click()
                                    clicked = True
                                    break
                            if clicked:
                                driver.execute_script("arguments[0].setAttribute('data-filled-by-assistant', 'true');", elem)
                                driver.execute_script("arguments[0].style.backgroundColor = '#dcfce7';", elem)
                                print(f"Selected option in '{name_attr or id_attr}' matching: {val}")
            except Exception as elem_err:
                pass
    except Exception as scan_err:
        print(f"Error scanning page elements: {scan_err}")

def run_portal_autofill(profile: dict, portal_url: str):
    """
    Spins up a Chrome browser, navigates to the portal, does initial filling synchronously,
    and returns. Also starts a background thread to keep filling as the user navigates.
    """
    options = webdriver.ChromeOptions()
    options.add_experimental_option("detach", True)
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("useAutomationExtension", False)
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    
    fill_map = {
        "name": profile.get("name"),
        "age": profile.get("age"),
        "gender": profile.get("gender"),
        "income": profile.get("annual_income"),
        "caste": profile.get("caste_category"),
        "state": profile.get("state"),
        "district": profile.get("district"),
        "occupation": profile.get("occupation"),
        "disability": profile.get("disability_status")
    }
    
    try:
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.maximize_window()
        
        target_url = portal_url
        for domain, redirect_url in PORTAL_REGISTRATION_REDIRECTS.items():
            if domain in portal_url.lower():
                target_url = redirect_url
                print(f"Redirecting directly to registration page: {target_url}")
                break
                
        driver.get(target_url)
        time.sleep(3)
        if "cannot be found" in driver.title.lower() or "404" in driver.title.lower() or "error" in driver.title.lower():
            driver.get(portal_url)
            time.sleep(3)
        
        # Do initial synchronous pre-fill so endpoint blocks until this finishes
        do_scan_and_fill(driver, fill_map)
        
        # Start background thread to monitor and fill fields dynamically for the next 10 minutes
        def background_monitor():
            start_time = time.time()
            while time.time() - start_time < 600:
                try:
                    # Check if window/driver is still open
                    _ = driver.current_url
                except Exception:
                    print("Browser closed by user. Exiting background monitor.")
                    break
                
                # Fill elements on the active page
                do_scan_and_fill(driver, fill_map)
                time.sleep(2)
                
        monitor_thread = threading.Thread(target=background_monitor, daemon=True)
        monitor_thread.start()
        print("Selenium initial fill completed. Background monitoring thread started.")
    except Exception as e:
        print(f"Error launching Selenium browser: {e}")
        raise e
