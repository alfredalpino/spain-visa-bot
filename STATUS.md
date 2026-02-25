# Spain Visa Bot – What We Have So Far

## Summary

Single-script BLS Spain Morocco visa bot (same style as France TLS-RDV-PY): **one Python file** + **.env** for credentials. Stack: **Selenium + undetected_chromedriver**, no MCP.

---

## Implemented

| Feature | Status |
|--------|--------|
| **Login** | ✅ Email → Verify → password (two-step, handles BLS hidden inputs) |
| **Login page robustness** | ✅ Retry up to 3 times with 5s wait (handles 403/slow load) |
| **CAPTCHA handling** | ✅ Auto: reCAPTCHA v2 + image via 2Captcha (set `CAPTCHA_API_KEY` in .env). Manual: solve in browser, press Enter, then bot clicks Submit and continues |
| **Post–manual CAPTCHA** | ✅ After you press Enter, bot clicks Submit/Verify so the page navigates and flow continues |
| **Config** | ✅ All in `bls_spain_bot.py` + `.env` (BLS_EMAIL, BLS_PASSWORD, optional BLS_PROXY, CAPTCHA_API_KEY, HEADLESS) |
| **End of run** | ✅ Logged in; you use the browser; press **Esc** to close |

---

## Not Yet Implemented

- **Booking flow** – `go_to_book_appointment()` is a stub (selectors for BLS “Book New Appointment” need to be confirmed).
- **Appointment monitoring** – `monitor_appointments()` is a stub (periodic check + optional email when a slot appears).

---

## Files

- **bls_spain_bot.py** – Only script (driver, login, CAPTCHA, stubs).
- **.env** – BLS_EMAIL, BLS_PASSWORD; optional: CAPTCHA_API_KEY, BLS_PROXY, HEADLESS.
- **requirements.txt** – selenium, undetected-chromedriver, python-dotenv, keyboard, requests, setuptools.
- **README.md** – Setup and run.

---

## Fix Applied (manual CAPTCHA “not moving forward”)

**Issue:** After you solved the CAPTCHA and pressed Enter, the bot did nothing because it never clicked the **Submit/Verify** button on the CAPTCHA page, so the site stayed on that page.

**Change:** After you press Enter (manual solve), the bot now:
1. Clicks the Submit/Verify button on the CAPTCHA page.
2. Waits 4 seconds for navigation.
3. Continues; you get “Logged in. You can use the browser; press 'Esc' to close it.”

Run again: solve the CAPTCHA in the browser → press Enter in the terminal → the bot will click Submit and the page should move to the dashboard (or next step). Then press **Esc** when you want to close the browser.
