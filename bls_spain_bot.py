"""
BLS Spain Morocco – Spain visa appointment bot (Python + Selenium + undetected_chromedriver).
Same flow as France bot (guide): 1) Know visa type 2) Fill application data 3) Book appointment at BLS.
Single script + .env + user_data.json. Login → CAPTCHA → Book New Appointment → fill form → submit → monitor slots.
"""

import json
import logging
import os
import smtplib
import sys
import time
from pathlib import Path

import undetected_chromedriver as uc
import keyboard
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select

try:
    from email.mime.text import MIMEText
except ImportError:
    MIMEText = None

# Load .env from same folder as this script
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(_env_path)
except ImportError:
    pass

# --- Config ---
BASE_URL = os.getenv("BLS_BASE_URL", "https://www.blsspainmorocco.net").strip().rstrip("/")
LOGIN_URL = f"{BASE_URL}/MAR/account/login"
HOME_URL = f"{BASE_URL}/MAR/home/index"
proxy = os.getenv("BLS_PROXY", "").strip()
HEADLESS = os.getenv("HEADLESS", "false").lower() in ("true", "1", "yes")
# 2Captcha API key for automatic CAPTCHA solving (reCAPTCHA v2 + image CAPTCHA). Set in .env for seamless auto-solve.
CAPTCHA_API_KEY = os.getenv("CAPTCHA_API_KEY", "").strip()
WAIT_TIMEOUT = 20
NAV_TIMEOUT = 60
LOGIN_PAGE_RETRIES = 3
LOGIN_PAGE_WAIT = 5
CAPTCHA_POLL_INTERVAL = 5
CAPTCHA_POLL_ATTEMPTS = 24  # ~2 min max for 2Captcha
USER_DATA_FILE = "user_data.json"
NOTIFY_EMAIL = os.getenv("NOTIFY_EMAIL", "").strip()
GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()
MONITOR_INTERVAL_SEC = int(os.getenv("MONITOR_INTERVAL_SEC", "300"))


def get_credentials():
    email = os.getenv("BLS_EMAIL", "").strip()
    password = os.getenv("BLS_PASSWORD", "").strip()
    if not email or not password:
        raise ValueError("Set BLS_EMAIL and BLS_PASSWORD in .env (copy from .env.example).")
    return {"email": email, "password": password}


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)


# --- Data: load/save user_data.json (like France bot) ---
def load_user_data(filename=None):
    filename = filename or Path(__file__).resolve().parent / USER_DATA_FILE
    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
        log.info("Loaded data from %s", filename)
        return data
    except FileNotFoundError:
        return None
    except Exception as e:
        log.warning("Could not load %s: %s", filename, e)
        return None


def save_user_data(data, filename=None):
    filename = filename or Path(__file__).resolve().parent / USER_DATA_FILE
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    log.info("Saved data to %s", filename)


def get_choice(prompt, options):
    """Ask user to choose by number; return selected option."""
    while True:
        print(prompt)
        for i, opt in enumerate(options, 1):
            print(f"  {i}. {opt}")
        try:
            choice = input("Enter number: ").strip()
            idx = int(choice)
            if 1 <= idx <= len(options):
                return options[idx - 1]
        except (ValueError, IndexError):
            pass
        print("Invalid. Try again.")


def _optional_input(prompt, default=""):
    """Return stripped input; empty string if user just presses Enter."""
    s = input(prompt).strip()
    return s if s else default


def _duration_days(dd_mm_yyyy_from, dd_mm_yyyy_to):
    """Return number of days between two DD/MM/YYYY strings; '' if parse fails."""
    try:
        from datetime import datetime
        d1 = datetime.strptime(dd_mm_yyyy_from, "%d/%m/%Y")
        d2 = datetime.strptime(dd_mm_yyyy_to, "%d/%m/%Y")
        return str(max(0, (d2 - d1).days))
    except Exception:
        return ""


def collect_spain_visa_data():
    """Collect Spain visa data into same JSON structure as France bot (user_data.json)."""
    data_path = Path(__file__).resolve().parent / USER_DATA_FILE
    if data_path.exists():
        use = input("Use last saved data? (yes/no): ").strip().lower()
        if use == "yes":
            loaded = load_user_data(str(data_path))
            if loaded:
                return loaded
    creds = get_credentials()

    # Options aligned with France bot schema (Spain/Morocco values)
    visa_types = ["Short-stay (Schengen ≤90 days)", "Long-stay (>90 days)"]
    cities = ["Casablanca", "Rabat", "Tanger", "Fès", "Oujda", "Marrakech"]
    travel_doc_types = ["Ordinary passport", "Diplomatic passport", "Service passport / Official passport"]
    plans = ["Tourism", "Business", "Family or private visit", "Study", "Medical reasons"]
    sex_options = ["Male", "Female", "Unspecified"]
    marital_options = ["Single", "Married", "Divorced", "Widowed", "Other"]
    job_options = ["Employee", "Student, trainee", "Retired", "Unemployed", "Other"]

    print("\n--- Spain visa application data (same structure as France user_data.json) ---\n")

    # Top-level (like France)
    data = {
        "email": creds["email"],
        "password": creds["password"],
        "nationality": "Morocco",
        "travel_with_family_member_eu": get_choice("Traveling with an EU family member?", ["No", "Yes"]),
        "place_of_submission": "Morocco",
        "city_of_submission": get_choice("City of submission (BLS centre):", cities),
        "visa_type": get_choice("Visa type:", visa_types),
        "main_destination": "Spain",
    }

    # Stay details
    print("\n--- Stay details ---")
    planned_arrival = input("Planned date of arrival (DD/MM/YYYY): ").strip()
    planned_departure = _optional_input("Planned date of departure (DD/MM/YYYY, or Enter to skip): ")
    duration = _duration_days(planned_arrival, planned_departure) if planned_departure else ""
    data["stay_details"] = {
        "travel_in_other_member_states": get_choice("Travel in other Schengen states?", ["No", "Yes"]),
        "planned_date_of_arrival": planned_arrival,
        "planned_date_of_departure": planned_departure or "",
        "duration_of_stay": duration,
        "number_of_entries": get_choice("Number of entries:", ["Multiple entries", "1 entry"]),
        "number_of_stays": _optional_input("Number of stays planned in Spain this year (or Enter for 1): ", "1"),
    }

    # Passport
    print("\n--- Travel document ---")
    data["passport"] = {
        "issuing_authority": "Morocco",
        "travel_document_type": get_choice("Document type:", travel_doc_types),
        "travel_document_number": input("Passport number: ").strip(),
        "date_of_issue": input("Date of issue (DD/MM/YYYY): ").strip(),
        "expiry_date": input("Expiry date (DD/MM/YYYY): ").strip(),
    }

    # Travel plan
    print("\n--- Travel plan ---")
    purpose = get_choice("Purpose:", plans)
    data["travel_plan"] = {"purpose": purpose, "main_purpose": purpose + " / Private visit"}

    # Personal / identity
    print("\n--- Your identity ---")
    data["personal_info"] = {
        "sex": get_choice("Sex:", sex_options),
        "marital_status": get_choice("Marital status:", marital_options),
        "last_name": input("Last name: ").strip(),
        "first_name": input("First name(s): ").strip(),
        "date_of_birth": input("Date of birth (DD/MM/YYYY): ").strip(),
        "place_of_birth": _optional_input("Place of birth (or Enter to skip): "),
        "country_of_birth": "Morocco",
    }
    if not data["personal_info"].get("nationality"):
        data["personal_info"]["nationality"] = "Morocco"

    # Address
    print("\n--- Address ---")
    data["address_info"] = {
        "address": _optional_input("Address (or Enter to skip): "),
        "city": _optional_input("City (or Enter to skip): "),
        "country": "Morocco",
        "phone_number": input("Phone number: ").strip(),
        "email_address": creds["email"],
    }

    # Identity / family (short, like France)
    data["identity_details"] = {
        "reside_outside_nationality_country": get_choice("Reside outside Morocco?", ["No", "Yes"]),
    }
    data["family"] = {
        "travel_with_french_national": "No",
        "travel_with_eu_member": get_choice("Travel with EU family member?", ["No", "Yes"]),
    }

    # Job (optional)
    print("\n--- Job (optional) ---")
    data["job_info"] = {
        "current_job": get_choice("Current job:", job_options),
        "sector": "Other activities",
        "employer_name": _optional_input("Employer name (or Enter to skip): "),
        "employer_address": _optional_input("Employer address (or Enter to skip): "),
        "employer_city": _optional_input("Employer city (or Enter to skip): "),
        "employer_country": "Morocco",
        "employer_phone": _optional_input("Employer phone (or Enter to skip): "),
        "employer_email": _optional_input("Employer email (or Enter to skip): "),
    }

    # Last visa
    data["last_visa"] = {
        "received_visa_within_59_months": get_choice("Schengen visa in last 59 months?", ["No", "Yes"]),
        "digital_fingerprints_taken": get_choice("Fingerprints taken for Schengen before?", ["No", "Yes"]),
    }

    data["skip_to_part_two"] = False
    data["application_id"] = ""

    save_user_data(data, str(data_path))
    return data


def send_email_notification(receiver_email, subject, message):
    """Send email via Gmail (use GMAIL_USER, GMAIL_APP_PASSWORD in .env)."""
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        log.warning("GMAIL_USER / GMAIL_APP_PASSWORD not set; skipping email.")
        return
    if not MIMEText:
        log.warning("email.mime not available; skipping email.")
        return
    try:
        msg = MIMEText(message)
        msg["Subject"] = subject
        msg["From"] = GMAIL_USER
        msg["To"] = receiver_email
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_USER, receiver_email, msg.as_string())
        log.info("Notification email sent to %s", receiver_email)
    except Exception as e:
        log.warning("Failed to send email: %s", e)


# --- Driver (like France bot) ---
def get_driver_with_undetected_settings(proxy=None):
    options = uc.ChromeOptions()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-webgl")
    options.add_argument("--disable-software-rasterizer")
    options.add_argument("--disable-webrtc")
    options.add_argument("--incognito")
    options.add_argument("--start-maximized")
    if HEADLESS:
        options.add_argument("--headless=new")

    capabilities = webdriver.DesiredCapabilities.CHROME.copy()
    if proxy:
        capabilities["proxy"] = {
            "proxyType": "MANUAL",
            "httpProxy": proxy,
            "sslProxy": proxy,
        }

    driver = uc.Chrome(options=options, desired_capabilities=capabilities)
    driver.delete_all_cookies()
    driver.set_page_load_timeout(NAV_TIMEOUT)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
    })
    return driver


# --- Helpers ---
def _find_first_visible(driver, by, value):
    elements = driver.find_elements(by, value)
    for el in elements:
        try:
            if el.is_displayed():
                return el
        except Exception:
            continue
    return None


def _wait_for_login_page(driver):
    """Wait for login form to be visible (handles slow load or 403)."""
    for attempt in range(LOGIN_PAGE_RETRIES):
        driver.get(LOGIN_URL)
        time.sleep(LOGIN_PAGE_WAIT)
        email_input = _find_first_visible(driver, By.CSS_SELECTOR, "input[type='text'], input[type='email']")
        if email_input:
            return True
        log.warning("Login form not ready (attempt %s/%s), retrying...", attempt + 1, LOGIN_PAGE_RETRIES)
    return False


# --- 2Captcha API (code-based, no MCP) ---
def _2captcha_send_and_poll(api_key, send_params, poll_key="request"):
    """Send task to 2Captcha and poll for result. Returns (True, result_value) or (False, None)."""
    try:
        import requests
    except ImportError:
        log.warning("requests not installed; pip install requests")
        return False, None

    resp = requests.post("https://2captcha.com/in.php", data={**send_params, "json": 1}, timeout=30)
    data = resp.json()
    if data.get("status") != 1:
        log.warning("2Captcha submit failed: %s", data)
        return False, None
    task_id = data.get("request")

    for _ in range(CAPTCHA_POLL_ATTEMPTS):
        time.sleep(CAPTCHA_POLL_INTERVAL)
        r = requests.get(
            "https://2captcha.com/res.php",
            params={"key": api_key, "action": "get", "id": task_id, "json": 1},
            timeout=10,
        )
        result = r.json()
        if result.get("status") == 1:
            return True, result.get(poll_key)
        if result.get("request") != "CAPCHA_NOT_READY":
            log.warning("2Captcha result: %s", result)
            return False, None
    log.warning("2Captcha timed out.")
    return False, None


def _solve_recaptcha_v2_with_2captcha(driver, api_key, page_url):
    """Solve reCAPTCHA v2 via 2Captcha and inject token. Returns True if solved and submitted."""
    sitekey_el = driver.find_elements(By.CSS_SELECTOR, "[data-sitekey]")
    if not sitekey_el:
        return False
    sitekey = sitekey_el[0].get_attribute("data-sitekey")
    if not sitekey:
        return False

    ok, token = _2captcha_send_and_poll(
        api_key,
        {"key": api_key, "method": "userrecaptcha", "googlekey": sitekey, "pageurl": page_url},
    )
    if not ok or not token:
        return False

    driver.execute_script(
        "document.querySelector('[id=\"g-recaptcha-response\"]').innerHTML = arguments[0];"
        "if (typeof ___grecaptcha_cfg !== 'undefined' && ___grecaptcha_cfg.clients) {"
        "  var clients = Object.values(___grecaptcha_cfg.clients);"
        "  for (var i = 0; i < clients.length; i++) {"
        "    if (clients[i].callback) { try { clients[i].callback(arguments[0]); } catch(e) {} }"
        "  }"
        "}",
        token,
    )
    log.info("reCAPTCHA token injected (2Captcha).")
    return True


def _solve_image_captcha_with_2captcha(driver, api_key):
    """Solve image CAPTCHA via 2Captcha: find captcha image, send base64, get text, fill input. Returns True if solved."""
    # Find captcha image: common patterns
    img = (
        _find_first_visible(driver, By.CSS_SELECTOR, "img[src*='captcha'], img[src*='Captcha'], img[id*='captcha'], img[class*='captcha']")
        or _find_first_visible(driver, By.CSS_SELECTOR, "form img")
    )
    if not img:
        return False

    try:
        import base64
        import requests
    except ImportError:
        return False

    # Get image as base64: prefer element screenshot (no cross-origin), else src
    try:
        img_b64 = img.screenshot_as_base64
    except Exception:
        src = img.get_attribute("src")
        if not src or not src.startswith(("http", "data:")):
            return False
        if src.startswith("data:"):
            # data:image/png;base64,...
            img_b64 = src.split(",", 1)[-1].strip()
        else:
            r = requests.get(src, timeout=10)
            r.raise_for_status()
            img_b64 = base64.b64encode(r.content).decode("ascii")

    if len(img_b64) > 500_000:  # 2Captcha limit ~100KB decoded; base64 ~4/3 of that
        log.warning("Captcha image too large for 2Captcha.")
        return False

    ok, text = _2captcha_send_and_poll(
        api_key,
        {"key": api_key, "method": "base64", "body": img_b64},
    )
    if not ok or not text:
        return False

    text = (text or "").strip()
    if not text:
        return False

    # Find input for captcha answer (common names/ids)
    answer_input = (
        _find_first_visible(driver, By.CSS_SELECTOR, "input[name*='captcha'], input[name*='answer'], input[id*='captcha'], input[placeholder*='captcha']")
        or _find_first_visible(driver, By.CSS_SELECTOR, "input[type='text']")
    )
    if not answer_input:
        log.warning("No captcha answer input found.")
        return False

    answer_input.clear()
    answer_input.send_keys(text)
    log.info("Image CAPTCHA answer filled (2Captcha).")
    return True


def _click_captcha_submit(driver):
    """Click submit/verify button on CAPTCHA page."""
    submit = (
        _find_first_visible(driver, By.XPATH, "//button[contains(., 'Verify')]")
        or _find_first_visible(driver, By.XPATH, "//button[contains(., 'Submit')]")
        or _find_first_visible(driver, By.XPATH, "//input[@type='submit']")
        or _find_first_visible(driver, By.XPATH, "//button[@type='submit']")
    )
    if submit:
        submit.click()
        time.sleep(3)
    return submit is not None


def _wait_for_captcha_solved(driver):
    """Seamless CAPTCHA: try reCAPTCHA v2, then image CAPTCHA (2Captcha), then manual fallback."""
    current_url = driver.current_url
    if "captcha" not in current_url.lower():
        return True

    log.info("CAPTCHA page detected; attempting automatic solve...")

    if CAPTCHA_API_KEY:
        # 1) Try reCAPTCHA v2
        if _solve_recaptcha_v2_with_2captcha(driver, CAPTCHA_API_KEY, current_url):
            _click_captcha_submit(driver)
            if "captcha" not in driver.current_url.lower():
                log.info("CAPTCHA passed (reCAPTCHA v2, 2Captcha).")
                return True

        # 2) Try image CAPTCHA
        time.sleep(1)
        if _solve_image_captcha_with_2captcha(driver, CAPTCHA_API_KEY):
            _click_captcha_submit(driver)
            if "captcha" not in driver.current_url.lower():
                log.info("CAPTCHA passed (image CAPTCHA, 2Captcha).")
                return True

        log.warning("Automatic CAPTCHA solve failed or wrong type; falling back to manual.")

    # 3) Manual: user solves in browser, then Enter — then we click Submit so the page actually navigates
    print("\n>>> Solve the CAPTCHA in the browser, then press Enter here to continue.\n")
    input("Press Enter after you have solved the CAPTCHA...")
    time.sleep(1)
    log.info("Clicking Submit/Verify to proceed after manual CAPTCHA...")
    _click_captcha_submit(driver)
    time.sleep(4)
    if "captcha" not in driver.current_url.lower():
        log.info("CAPTCHA passed (manual solve).")
    return True


# --- Login flow ---
def _fill_email_and_verify(driver, wait, email):
    if not _wait_for_login_page(driver):
        screenshot_path = Path(__file__).parent / "login-failed.png"
        driver.save_screenshot(str(screenshot_path))
        log.warning("Screenshot saved to %s", screenshot_path)
        raise RuntimeError("Login page did not load after retries (possible 403 or slow site).")

    email_input = _find_first_visible(driver, By.CSS_SELECTOR, "input[type='text'], input[type='email']")
    if not email_input:
        raise RuntimeError("No visible email input found on login page")
    email_input.clear()
    email_input.send_keys(email)
    log.info("Email entered.")
    verify_btn = (
        _find_first_visible(driver, By.XPATH, "//button[contains(., 'Verify')]")
        or _find_first_visible(driver, By.XPATH, "//input[@type='submit' and contains(translate(@value, 'VERIFY', 'verify'), 'verify')]")
    )
    if not verify_btn:
        raise RuntimeError("Verify button not found")
    verify_btn.click()
    log.info("Clicked Verify.")
    time.sleep(2)


def _fill_password_and_submit(driver, wait, password):
    pwd_input = _find_first_visible(driver, By.CSS_SELECTOR, "input[type='password']")
    if not pwd_input:
        raise RuntimeError("No visible password input found after Verify")
    pwd_input.clear()
    pwd_input.send_keys(password)
    log.info("Password entered.")
    submit_btn = (
        _find_first_visible(driver, By.XPATH, "//button[contains(., 'Login')]")
        or _find_first_visible(driver, By.XPATH, "//button[contains(., 'Sign in')]")
        or _find_first_visible(driver, By.XPATH, "//input[@type='submit']")
        or _find_first_visible(driver, By.XPATH, "//button[@type='submit']")
    )
    if not submit_btn:
        raise RuntimeError("Login submit button not found")
    submit_btn.click()
    log.info("Clicked login submit.")
    time.sleep(4)


def login(driver, wait):
    creds = get_credentials()
    try:
        _fill_email_and_verify(driver, wait, creds["email"])
        _fill_password_and_submit(driver, wait, creds["password"])
    except Exception as e:
        log.error("Login failed: %s", e)
        return False

    # Wait for redirect (may land on CAPTCHA page)
    time.sleep(3)
    if "captcha" in driver.current_url.lower():
        _wait_for_captcha_solved(driver)
        time.sleep(2)

    if "/account/login" in driver.current_url and "captcha" not in driver.current_url.lower():
        log.warning("Still on login URL; login may have failed.")
        return False
    log.info("Login completed. Current URL: %s", driver.current_url)
    return True


# --- Post-login: Book appointment (guide step 3) ---
def go_to_book_appointment(driver, wait):
    """From dashboard: click the header/navbar 'Book New Appointment' button (not the Step 2 'Book Now')."""
    driver.get(HOME_URL)
    time.sleep(3)
    # Prefer the header/navbar "Book New Appointment" (exact text)
    book_btn = (
        _find_first_visible(driver, By.LINK_TEXT, "Book New Appointment")
        or _find_first_visible(driver, By.XPATH, "//a[normalize-space(text())='Book New Appointment']")
        or _find_first_visible(driver, By.XPATH, "//*[contains(@class,'nav') or ancestor::header]//a[contains(., 'Book New Appointment')]")
        or _find_first_visible(driver, By.PARTIAL_LINK_TEXT, "Book New Appointment")
    )
    if book_btn:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", book_btn)
        time.sleep(0.5)
        book_btn.click()
        time.sleep(4)
        log.info("Clicked header 'Book New Appointment'; navigated to booking.")
    else:
        log.warning("Header 'Book New Appointment' not found. Try clicking it manually.")


def _safe_fill(driver, by, value, text):
    """Fill first visible element matching (by, value) with text. Returns True if filled."""
    if not text:
        return False
    el = _find_first_visible(driver, by, value)
    if el:
        try:
            el.clear()
            el.send_keys(str(text).strip())
            return True
        except Exception:
            pass
    return False


def _safe_select_by_text(driver, by, value, text):
    """Select option by visible text in first visible select. Returns True if selected."""
    if not text:
        return False
    try:
        el = _find_first_visible(driver, by, value)
        if el and el.tag_name.lower() == "select":
            Select(el).select_by_visible_text(str(text).strip())
            return True
    except Exception:
        pass
    return False


def _fill_one_field(driver, label, value, id_selector=None, name_patterns=None):
    """Try to fill one logical field by ID then by name patterns. Returns True if any fill succeeded."""
    if not value:
        return False
    if id_selector and _safe_fill(driver, By.ID, id_selector, value):
        log.info("Filled %s: %s", label, id_selector)
        return True
    if name_patterns:
        for pattern in name_patterns if isinstance(name_patterns, (list, tuple)) else [name_patterns]:
            if _safe_fill(driver, By.CSS_SELECTOR, f"input[name*='{pattern}'], input[id*='{pattern}']", value):
                log.info("Filled %s (by name/id pattern)", label)
                return True
    return False


def fill_bls_booking_form(driver, wait, data):
    """Fill the BLS appointment form with all user details from user_data."""
    time.sleep(3)
    pi = data.get("personal_info", {})
    addr = data.get("address_info", {})
    passport = data.get("passport", {})
    stay = data.get("stay_details", {})

    # Reference / application ID (if any)
    _fill_one_field(driver, "application_id", data.get("application_id", ""), "f_cai", ["cai", "ref", "reference"])

    # Personal: last name, first name, date of birth, nationality
    _fill_one_field(driver, "last_name", pi.get("last_name"), "f_pers_surnames", ["surname", "last", "nom", "pers_surnames"])
    _fill_one_field(driver, "first_name", pi.get("first_name"), "f_pers_givennames", ["given", "first", "prenom", "pers_givennames"])
    _fill_one_field(driver, "date_of_birth", pi.get("date_of_birth"), "f_pers_birth_date", ["birth", "dob", "naissance", "pers_birth"])
    _safe_select_by_text(driver, By.CSS_SELECTOR, "select[id*='nationality'], select[name*='nationality']", pi.get("nationality", "Morocco"))
    _fill_one_field(driver, "nationality", pi.get("nationality"), None, ["nationality"])

    # Passport: number, date of issue, expiry
    _fill_one_field(driver, "passport_number", passport.get("travel_document_number"), "f_pass_num", ["pass", "passport", "document", "travel_doc"])
    _fill_one_field(driver, "passport_issue_date", passport.get("date_of_issue"), None, ["issue", "release", "date_issue"])
    _fill_one_field(driver, "passport_expiry", passport.get("expiry_date"), None, ["expir", "expiry", "validity"])

    # Contact: phone, email
    _fill_one_field(driver, "phone", addr.get("phone_number"), "f_pers_mobile_phone", ["phone", "mobile", "tel"])
    _fill_one_field(driver, "email", addr.get("email_address") or data.get("email"), None, ["email", "mail"])

    # Stay / travel: planned arrival or departure date
    _fill_one_field(driver, "arrival_date", stay.get("planned_date_of_arrival"), "fi_trav_origin_departure_date", ["arrival", "departure", "origin", "travel_date", "trav_origin"])

    # Visa type and city (often dropdowns)
    _safe_select_by_text(driver, By.CSS_SELECTOR, "select[id*='visa'], select[name*='visa']", data.get("visa_type", ""))
    _safe_select_by_text(driver, By.CSS_SELECTOR, "select[id*='city'], select[name*='city'], select[id*='centre'], select[id*='town']", data.get("city_of_submission", ""))
    _fill_one_field(driver, "city", data.get("city_of_submission"), None, ["city", "centre", "town"])

    log.info("Finished filling all user details. Complete any remaining fields manually if needed.")


def wait_for_user_confirmation_and_submit(driver, wait):
    """Wait for user to finish manual answers, then click Submit / Envoyer (like France bot)."""
    while True:
        reply = input("Did you finish answering the form manually? (yes/no): ").strip().lower()
        if reply == "yes":
            break
        if reply == "no":
            print("Complete the form in the browser, then type 'yes'.")
        else:
            print("Type 'yes' or 'no'.")
    log.info("Clicking Submit / Envoyer...")
    submit = (
        _find_first_visible(driver, By.XPATH, "//button[contains(., 'Envoyer')]")
        or _find_first_visible(driver, By.XPATH, "//button[contains(., 'Submit')]")
        or _find_first_visible(driver, By.XPATH, "//input[@type='submit']")
        or _find_first_visible(driver, By.CSS_SELECTOR, "button.tls-button-primary")
    )
    if submit:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", submit)
        submit.click()
        time.sleep(3)
    # Second Envoyer and Confirmer popup (like France)
    submit2 = _find_first_visible(driver, By.XPATH, "//button[contains(., 'Envoyer') and contains(@class, 'button-neo-outer')]")
    if submit2:
        submit2.click()
        time.sleep(2)
    confirm = _find_first_visible(driver, By.XPATH, "//button[contains(., 'Confirmer')]") or _find_first_visible(driver, By.XPATH, "//button[contains(., 'Confirm')]")
    if confirm:
        confirm.click()
        log.info("Clicked Confirmer.")
    time.sleep(2)


def check_appointments(driver, wait):
    """Return True if an appointment slot appears to be available (time picker or slot list)."""
    try:
        for selector in [
            (By.CLASS_NAME, "tls-appointment-time-picker"),
            (By.CSS_SELECTOR, "[class*='appointment'][class*='time']"),
            (By.CSS_SELECTOR, "[class*='slot']"),
            (By.XPATH, "//*[contains(@class,'calendar') or contains(@class,'slot')]"),
        ]:
            el = driver.find_elements(selector[0], selector[1])
            for e in el:
                if e.is_displayed() and e.text.strip():
                    log.info("Appointment slot area found with content.")
                    return True
    except Exception as e:
        log.debug("check_appointments: %s", e)
    return False


def close_no_appointment_popup(driver, wait):
    """Close 'no appointment available' popup if present (like France bot)."""
    try:
        for class_part in ["tls-popup-body-slot", "popup", "modal"]:
            popups = driver.find_elements(By.CSS_SELECTOR, f"[class*='{class_part}']")
            for pop in popups:
                if not pop.is_displayed():
                    continue
                btn = pop.find_elements(By.CSS_SELECTOR, "button[class*='primary'], button[class*='confirm'], input[type='button']")
                for b in btn:
                    if b.is_displayed():
                        b.click()
                        log.info("Closed no-appointment popup.")
                        return
    except Exception:
        pass


def monitor_appointments(driver, wait, data):
    """Monitor for appointment slots; send email when one is found (like France bot)."""
    to_email = NOTIFY_EMAIL or data.get("email", "")
    if not to_email:
        log.warning("No NOTIFY_EMAIL or email in data; cannot send notification.")
    interval = MONITOR_INTERVAL_SEC
    attempt = 0
    while True:
        attempt += 1
        log.info("Checking for slots (attempt %s)...", attempt)
        driver.refresh()
        time.sleep(min(interval, 60))
        close_no_appointment_popup(driver, wait)
        time.sleep(10)
        if check_appointments(driver, wait):
            log.info("Slot detected!")
            if to_email and (GMAIL_USER and GMAIL_APP_PASSWORD):
                send_email_notification(
                    to_email,
                    "Spain Visa – Appointment Slot Available",
                    "An appointment slot appears to be available on BLS Spain Morocco. Log in to confirm your booking.",
                )
            else:
                print(">>> Slot detected! Log in to BLS to book. <<<")
            return
        log.info("No slot yet; next check in %s s.", interval)


# --- Main (same flow as France bot: login → book → fill form → submit → monitor) ---
def main():
    get_credentials()
    log.info("Starting BLS Spain Morocco bot (headless=%s).", HEADLESS)
    if CAPTCHA_API_KEY:
        log.info("Automatic CAPTCHA solving enabled (2Captcha: reCAPTCHA v2 + image).")
    # Load or collect Spain visa data (guide: visa type, city, documents, etc.)
    data = load_user_data()
    if not data:
        data = collect_spain_visa_data()
    driver = get_driver_with_undetected_settings(proxy=proxy if proxy else None)
    wait = WebDriverWait(driver, WAIT_TIMEOUT)
    try:
        if not login(driver, wait):
            log.error("Login failed. Check credentials and run again.")
            sys.exit(1)
        # Step 3 (guide): Book appointment at BLS
        go_to_book_appointment(driver, wait)
        fill_bls_booking_form(driver, wait, data)
        wait_for_user_confirmation_and_submit(driver, wait)
        # Optional: monitor for slots (like France bot)
        do_monitor = input("Start monitoring for appointment slots? (yes/no): ").strip().lower()
        if do_monitor == "yes":
            monitor_appointments(driver, wait, data)
        log.info("Done. Press 'Esc' to close the browser.")
        keyboard.wait("esc")
    except Exception as e:
        log.error("Error: %s", e)
        raise
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
