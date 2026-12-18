# ISHONCH — Digital Literacy Platform

**Tagline:** *Raqamli dunyoda ishonch bilan.* (Digital confidence for everyone.)

ISHONCH is a production-oriented, accessible, multilingual Django web application designed for adults aged 40+ in Uzbekistan to learn digital safety, simulated online payments, smartphone usage, internet literacy, and digital services through practical exercises and realistic simulations.

---

## Key Features

- **3-Language Experience (`uz`, `uz-cyrl`, `ru`)**:
  - Dedicated first-visit language selection screen (**O‘zbekcha**, **Ўзбекча**, **Русский**).
  - Saved in both user account (`UserLanguagePreference`) and browser cookies/session; never re-asks on login; changeable in Settings.
  - 100% translated UI (`.po`/`.mo` compiled catalogs) and database content (`*Translation` tables) with zero mixed languages on a page.
- **Accessible 40+-First Design**:
  - Large typography (18px base + optional `Aa+` Large Text mode), minimum 52px tap targets, high-contrast Navy / Trust Blue / Teal palette, keyboard navigation, skip link, and responsive mobile-first layouts.
  - Optional browser Web Speech API **Voice Guidance** (Play, Pause, Replay, On/Off) with graceful text fallback.
- **5 Courses & 36 Complete Lessons**:
  - Cyber Safety (8), Money Skills (8), Smartphone Skills (9), Internet Skills (6), Digital Services (5).
  - Every lesson includes Simple Explanation, Example, Step-by-Step Demonstration, Interactive Exercise, Key Takeaway, and Final Knowledge Check.
- **Database-Driven Interactive Simulation Engine (14 Multi-Step Scenarios)**:
  - 6 Cyber Safety + 6 Money Skills + 2 Bonus scenarios with fictional interfaces (`Ishonch Demo Pay`, `Demo Bank`, SMS, Telegram chat, phone call, browser).
  - HTMX-enhanced instant step feedback (with full non-JS fallback), plain-language mistake explanations, hints, retry, repeat, and independent completion tracking.
  - **Safety Guarantee:** Never connects to real banks or government systems; never asks for real card numbers, PINs, CVVs, SMS codes, or bank passwords.
- **Digital Independence Index (DII) & Achievements**:
  - Visual breakdown across Cyber Safety, Money Skills, Smartphone, Internet/Services, Independent Task Completion, and Consistency — with transparent calculation formula and clear educational disclaimer.
- **Consent-Based Family Dashboard**:
  - Invite links, explicit learner consent required before viewing progress, one-click revocation, encouragement messages, and strict privacy (no private email/password/payment info exposed).
- **Freemium Subscriptions & Payment Abstraction Layer**:
  - Free (0 UZS), Standard (19,900 UZS/mo), Family (29,900 UZS/mo — up to 2 learner profiles). Prices configurable by admins.
  - Pluggable provider interface (`apps/subscriptions/providers/`) starting with safe **Test Mode** using HMAC-verified confirmation tokens (no card storage, no automatic recurring billing).
- **Admin CMS & Analytics Dashboard (`/manage/` & `/admin/`)**:
  - North Star Metric (users independently completing ≥1 digital task per week), active learners, completion rates, independent success rate, conversion, MRR, retention, translation coverage, pricing editor, and feedback queue.
- **PWA-Ready**: `/manifest.json`, SVG icon, and service worker (`/sw.js`).

---

## Local Development Setup

### 1. Create virtual environment & install dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

- For **PostgreSQL**, set `DATABASE_URL=postgresql://user:pass@localhost:5432/ishonch`.
- For quick local testing without a local Postgres server, leave `DATABASE_URL` empty to fall back automatically to SQLite (`db.sqlite3`).

### 3. Apply migrations, compile translations & seed MVP content

```bash
python i18n/build_locale.py
python manage.py migrate
python manage.py seed_ishonch --with-demo-users
```

### 4. Run development server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

### Demo Accounts (created when `--with-demo-users` is passed)

| Role | Email | Password |
|------|-------|----------|
| Administrator | `admin@ishonch.uz` | `AdminIshonch2026!` |
| Learner | `dilbar@ishonch.uz` | `LearnerIshonch2026!` |
| Family Member | `aziza@ishonch.uz` | `FamilyIshonch2026!` |

> Change or remove demo accounts before production launch.

---

## Running Automated Tests

```bash
python manage.py test tests -v 2
```

---

## Deploying to Vercel (with PostgreSQL)

ISHONCH is configured for **Vercel Python (Fluid Compute)** with automatic `collectstatic` and CDN static serving (`vercel.json`, `pyproject.toml`, `requirements.txt`, `.python-version`, `config/wsgi.py`).

1. **Push this repository** to GitHub, GitLab, or Bitbucket (or deploy directly via Vercel CLI).
2. **Create a Vercel project** and attach a managed **PostgreSQL** database from the Vercel Marketplace (e.g., **Neon** or **Supabase**), which automatically provides `DATABASE_URL` / `POSTGRES_URL`.
3. **Set Environment Variables** in Vercel Project Settings:
   - `DJANGO_SECRET_KEY`: strong random 50+ char string
   - `DJANGO_DEBUG`: `False`
   - `DJANGO_ALLOWED_HOSTS`: `.vercel.app,yourdomain.uz`
   - `DJANGO_CSRF_TRUSTED_ORIGINS`: `https://*.vercel.app,https://yourdomain.uz`
   - `DATABASE_URL`: (provided by Neon/Postgres integration)
   - `ISHONCH_PAYMENT_PROVIDER`: `test`
   - `ISHONCH_PAYMENT_SECRET`: strong random secret
4. **Run migrations and seed once** against your production PostgreSQL database (using your pulled `.env.local` or CI step):
   ```bash
   python manage.py migrate
   python manage.py seed_ishonch
   python manage.py createsuperuser
   ```
5. **Deploy**:
   ```bash
   vercel --prod
   ```

---

## Security & Privacy Summary

- Strict CSRF, HttpOnly/SameSite session cookies, HSTS & SSL redirect when `DEBUG=False`, `X-Frame-Options: DENY`.
- Role-based access control (`learner`, `family`, `admin`).
- Full account deletion with password confirmation (`/accounts/delete/`).
- Zero storage of card numbers, PINs, CVVs, or SMS codes.
- All payment and public-service lessons use clearly marked fictional demonstration screens.
