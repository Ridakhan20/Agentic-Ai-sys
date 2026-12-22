# Agentic AI Assistant — Cloud Deployment (SNA Assignment)

A minimal but complete **Agentic AI** web application and the cloud/Linux
infrastructure to host it, built for the *System and Network Administration*
assignment **“Cloud Infrastructure Setup for an Agentic AI System and Its
Network.”**

The agent receives natural-language instructions and carries them out using
**tools/functions** (calculator, clock, database-backed notes, text analysis),
driven by an **LLM**: the deployed system uses **Groq** (model
`openai/gpt-oss-120b`) through its OpenAI-compatible API; Anthropic Claude,
OpenAI and a local Ollama model also work, and a built-in **mock** planner
runs with no API key. Every request and tool call is persisted to
**PostgreSQL**. It is served by **FastAPI + Gunicorn/Uvicorn** behind **Nginx**
on an **Ubuntu** cloud VM.

---

## 1. Features at a glance

| Area | What it does |
|------|--------------|
| Agentic loop | LLM decides which tool to call, executes it, feeds the result back, repeats until it has a final answer |
| Tools (≥2) | `calculator`, `current_datetime`, `save_note`, `list_notes`, `text_stats` |
| LLM providers | `openai` (OpenAI, **Groq**, Ollama — any OpenAI-compatible endpoint), `anthropic`, or `mock` (no key needed), chosen by env var |
| Web + API | HTML chat UI at `/`, JSON API at `/api/chat`, `/api/history`, `/api/health` |
| Database | PostgreSQL (prod) / SQLite (dev) via SQLAlchemy; stores requests, tool-call history, notes |
| Security | env-var secrets, non-root service, UFW firewall, SSH key auth, systemd sandboxing, backups |

---

## 2. Project structure

```
agentic-ai-sysadmin/
├── app/
│   ├── config.py        # settings from environment variables (no hard-coded secrets)
│   ├── database.py      # SQLAlchemy engine/session/Base
│   ├── models.py        # ORM: agent_requests, tool_calls, notes
│   ├── tools.py         # the agent's tools + JSON schemas
│   ├── agent.py         # the agent loop + LLM provider adapters (anthropic/openai/mock)
│   ├── schemas.py       # Pydantic API models
│   └── main.py          # FastAPI app (web UI + JSON API)
├── templates/index.html # chat interface
├── static/              # app.js, style.css
├── deploy/
│   ├── setup_server.sh      # one-shot server provisioning
│   ├── agentic-ai.service   # systemd unit (Gunicorn/Uvicorn)
│   ├── nginx.conf           # reverse proxy
│   ├── firewall.sh          # UFW rules
│   ├── sshd_hardening.conf  # SSH hardening drop-in
│   ├── backup.sh / restore.sh
├── sql/schema.sql       # PostgreSQL schema + least-privilege grants
├── tests/test_app.py    # pytest suite
├── run_demo.py          # CLI demo (no server needed)
├── requirements.txt
└── .env.example         # copy to .env and fill in (never committed)
```

---

## 3. Run it locally (2 minutes, no API key)

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # defaults to LLM_PROVIDER=mock + SQLite

# Option A — command-line demo:
python run_demo.py

# Option B — web app:
uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

Run the tests:

```bash
pytest -q
```

### Use a real LLM
Edit `.env`:

```ini
# Groq (free tier, used by the deployed system):
LLM_PROVIDER=openai
LLM_MODEL=openai/gpt-oss-120b
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_API_KEY=gsk_...         # your Groq key

# or Anthropic Claude:
# LLM_PROVIDER=anthropic
# LLM_MODEL=claude-sonnet-5-5
# ANTHROPIC_API_KEY=sk-ant-...
```

Groq's free tier allows about 10 requests per minute for this model; when the
limit is hit the app shows "The AI service is busy… please wait a minute".

---

## 4. Deploy to a cloud VM (Ubuntu 22.04/24.04)

Full step-by-step is in the **technical report (Appendix A)**. Summary:

```bash
# 1) SSH into the VM, then get the project onto it (pick ONE):
#    a) upload the ZIP from your PC:
#       scp -i agentic-ai-key.pem agentic-ai-sysadmin-source.zip ubuntu@<PUBLIC_IP>:~
#       ssh -i agentic-ai-key.pem ubuntu@<PUBLIC_IP>
#       sudo apt install -y unzip && unzip agentic-ai-sysadmin-source.zip
#    b) OR clone from GitHub:
#       git clone <your-repo-url> ~/agentic-ai-sysadmin

# 2) Run the ONE-COMMAND installer. It auto-creates the .env + a strong DB
#    password and installs/starts everything (packages, venv, PostgreSQL,
#    systemd, Nginx, UFW):
sudo bash ~/agentic-ai-sysadmin/deploy/setup_server.sh

# 3) Verify
curl http://127.0.0.1/api/health
systemctl status agentic-ai
# then open http://<SERVER_PUBLIC_IP>/ in a browser

# (Optional) use a real LLM instead of the default mock mode:
sudo nano /opt/agentic-ai/.env          # set the 4 LLM lines shown in section 3
sudo systemctl restart agentic-ai
```

Then browse to `http://<SERVER_PUBLIC_IP>/`.

### Harden SSH (after confirming key login works in a second terminal)
```bash
sudo cp deploy/sshd_hardening.conf /etc/ssh/sshd_config.d/99-hardening.conf
sudo sshd -t && sudo systemctl restart ssh
```

### Schedule daily backups
```bash
sudo crontab -e
# add:
0 2 * * * /opt/agentic-ai/deploy/backup.sh >> /var/log/agentic-backup.log 2>&1
```

---

## 5. API reference

| Method | Path | Body / Query | Purpose |
|--------|------|--------------|---------|
| `GET`  | `/` | — | HTML chat interface |
| `POST` | `/api/chat` | `{ "prompt": "..." }` | Run the agent; returns answer + tool trace |
| `GET`  | `/api/history` | `?limit=20` | Recent requests from the database |
| `GET`  | `/api/health` | — | Liveness + (masked) config |

Example:

```bash
curl -s -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"prompt":"calculate 25*4 and what time is it in Asia/Karachi"}'
```

---

## 6. Security notes

- **No secrets in code.** All credentials come from environment variables
  (`.env`, `chmod 600`, loaded by systemd `EnvironmentFile`). `.env` is
  git-ignored; `.env.example` ships placeholders only.
- The app and PostgreSQL bind to **127.0.0.1** — only Nginx (80/443) and SSH
  (22) are exposed, enforced by both the **cloud security group** and **UFW**.
- The service runs as a **non-root** user with systemd sandboxing.

---

## 7. License / academic note

Created for an academic assignment. You must understand and be able to explain
every part of this implementation — read the technical report alongside the
code.
