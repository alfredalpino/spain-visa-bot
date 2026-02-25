# Spain Visa Bot (BLS Spain Morocco)

Automate booking a Spain visa appointment at BLS Morocco. One script, same flow as the France visa bot.

---

## Step 1 — Setup

```bash
cd spain-visa-bot
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

- Copy `.env.example` → `.env`
- Set `BLS_EMAIL` and `BLS_PASSWORD` in `.env`
- (Optional) Set `CAPTCHA_API_KEY` for automatic CAPTCHA; or solve it manually in the browser.
- Chrome/Chromium must be installed.

---

## Step 2 — Data

**Option A — Collect now (recommended first time)**  
Run the bot; when asked “Use last saved data?”, type **no**. Answer the prompts (visa type, city, passport, personal info, stay dates, etc.). Data is saved to `user_data.json`.

**Option B — Use existing data**  
Copy `user_data.json.example` to `user_data.json`, fill in your details, or copy your France bot `user_data.json` and adjust city/place for Spain/Morocco.

---

## Step 3 — Run the bot

```bash
python bls_spain_bot.py
```

- If `user_data.json` exists: “Use last saved data?” → **yes** or **no**.
- Bot opens Chrome, goes to BLS, and logs in (email → Verify → password).
- **CAPTCHA:** Solve in the browser if asked, then press **Enter** in the terminal (or use 2Captcha via `CAPTCHA_API_KEY`).
- Bot clicks **Book New Appointment** in the header and fills the form from your data.
- Complete any extra questions in the browser, then in the terminal type **yes** when asked “Did you finish answering the form manually?”. Bot clicks Submit / Envoyer and Confirmer.
- Optional: “Start monitoring for appointment slots?” → **yes** to refresh and get an email when a slot appears (set `NOTIFY_EMAIL` and Gmail in `.env`).
- Press **Esc** in the terminal to close the browser when done.

---

## Step-by-step summary

| Step | Action |
|------|--------|
| 1 | Install: `cd spain-visa-bot`, create venv, `pip install -r requirements.txt` |
| 2 | Config: copy `.env.example` → `.env`, set `BLS_EMAIL`, `BLS_PASSWORD` |
| 3 | Data: run bot and answer prompts to create `user_data.json`, or copy/fill from `user_data.json.example` |
| 4 | Run: `python bls_spain_bot.py` |
| 5 | In browser: log in, solve CAPTCHA if needed |
| 6 | Bot: clicks Book New Appointment, fills form |
| 7 | You: finish any remaining fields, type **yes** in terminal → bot submits |
| 8 | Optional: start slot monitoring; press **Esc** to exit |

---

## Files

| File | Purpose |
|------|--------|
| `bls_spain_bot.py` | Main script (login, book, fill form, monitor) |
| `.env` | BLS credentials; optional: CAPTCHA key, Gmail for notifications |
| `user_data.json` | Your application data (same schema as France bot); created when you collect |
| `user_data.json.example` | Example schema; copy to `user_data.json` and fill |
