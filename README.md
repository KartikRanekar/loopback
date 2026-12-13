# LOOPBACK

Student Support Continuity Engine — initial monorepo foundation.

## Repository layout

```text
loopback/
├── backend/                 # FastAPI service
├── frontend/                # Stitch UI integration later (Next.js)
├── knowledge_base/          # Approved departmental documents for RAG ingestion
├── docs/                    # Architecture and engineering notes
├── .env.example             # Environment variable template; no secrets
└── .gitignore
```

## Local backend setup (Windows PowerShell)

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements-dev.txt
Copy-Item .env.example .env
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Open `http://127.0.0.1:8000/docs` and check `http://127.0.0.1:8000/api/v1/health`.

Run the health test from the repository root:

```powershell
$env:PYTHONPATH = "backend"
pytest backend/tests -q
```

## Environment variables

Copy `.env.example` to `.env` and fill credentials only on your machine or in the hosting provider's
secret/environment-variable settings. Never commit `.env`, database passwords, LLM keys, Chroma
keys or email-provider keys. Never place server credentials in frontend environment variables.

## GitHub initialization

Create an empty **private** repository named `loopback` (do not add a README, license or .gitignore
because this starter already contains them), then run from this folder:

```powershell
git init
git branch -M main
git add .
git status
git commit -m "chore: initialize LOOPBACK monorepo foundation"
git remote add origin https://github.com/YOUR_USERNAME/loopback.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your GitHub username. Verify `.env` is not listed by `git status` before
committing. For a GitHub CLI alternative, use `gh auth login` then `gh repo create loopback --private --source=. --remote=origin --push`.

## Render deployment later

The backend service will use:
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/api/v1/health`

The frontend will be configured as a separate service after the Stitch pages have been integrated.
