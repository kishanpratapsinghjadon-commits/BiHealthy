# HealthTrack AI

HealthTrack AI is a responsive full-stack personal health tracker. It supports private accounts, editable daily logs, habit and hydration tracking, sleep and nutrition inputs, automatic daily reports, analytics, goal settings, JSON export, and PDF report downloads.

## Run locally

1. Start the API:

   ```powershell
   cd backend
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

2. In a second terminal, start the app:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

Open the local address shown by Vite (normally `http://localhost:5173`).

## Data and privacy

- The default development database is a local SQLite file (`backend/healthtrack.db`). Set `DATABASE_URL` to a PostgreSQL connection string for production.
- Authentication uses hashed passwords and signed access tokens. Always set a strong `SECRET_KEY` and use HTTPS in production.
- Reports are deliberately evidence-bound: missing health data is called out as missing instead of inferred, and the report is not medical advice.
- Add `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`) to enable a short AI-written reflection. The score, analyses, priorities, and data safeguards remain deterministic; the AI receives only those validated facts.
- Use **Settings → Export my data** for a portable JSON archive. Each daily report can also be downloaded as PDF.
