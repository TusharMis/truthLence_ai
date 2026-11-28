# 🚀 TruthLens AI — Deployment Guide

This guide details how to deploy **TruthLens AI** into production, featuring the **Render (Backend) + Vercel (Frontend)** decoupled architecture, as well as single-host options (Streamlit Cloud, Docker, VPS).

---

## ⚡ Architecture: Render (Backend REST API) + Vercel (Frontend)

TruthLens AI is decoupled into a high-performance **FastAPI Backend** and a modern **Web Client**:
- **Backend on Render:** Hosts the 4 cognitive agents, search tools, and Gemini LLM via FastAPI (`api.py`).
- **Frontend on Vercel:** Hosts the sleek Linear/Perplexity dark-mode client (`web/`) on Vercel's global Edge CDN.

```mermaid
flowchart LR
    User([Browser / User]) -->|HTTPS| Vercel[Vercel Edge Frontend\nweb/ via vercel.json]
    Vercel -->|REST API & JSON /api/investigate| Render[Render Web Service\nFastAPI api:app]
    Render --> Gemini[Google Gemini GenAI]
    Render --> Search[Tavily / DuckDuckGo]
```

---

### Step 1: Deploy Backend to Render

1. Sign in to **[dashboard.render.com](https://dashboard.render.com/)**.
2. Click **"New +"** > **"Web Service"**.
3. Connect your repository: **`TusharMis/truthLence_ai`**.
4. Configure the Web Service:
   - **Name:** `truthlens-backend-api` (or your choice)
   - **Region:** Any (e.g. Oregon or Frankfurt)
   - **Branch:** `main`
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn api:app --host 0.0.0.0 --port $PORT`
   - **Plan:** `Free`
5. Under **Environment Variables**, add:
   - `PYTHON_VERSION`: `3.11.9`
   - `GEMINI_API_KEY`: `your_actual_gemini_api_key_here`
   - `TAVILY_API_KEY`: `your_actual_tavily_api_key_here` (optional, falls back to DuckDuckGo)
   - `SEARCH_ENGINE`: `tavily`
   - `GEMINI_MODEL`: `gemini-2.5-flash`
6. Click **"Create Web Service"**.
7. Wait 2–3 minutes until the build succeeds. Render will provide a public URL like:
   `https://truthlens-backend-api.onrender.com`
8. Verify it by visiting `https://truthlens-backend-api.onrender.com/health` (should return `{"status":"healthy"}`).
   You can also test the interactive docs at `https://truthlens-backend-api.onrender.com/docs`.

---

### Step 2: Deploy Frontend to Vercel

1. Sign in to **[vercel.com](https://vercel.com/)** with your GitHub account.
2. Click **"Add New..."** > **"Project"**.
3. Import your repository: **`TusharMis/truthLence_ai`**.
4. Vercel automatically detects the repository configuration:
   - **Framework Preset:** `Other`
   - **Root Directory:** `./` (or `web`) — `vercel.json` automatically routes traffic to `/web`.
   - **Build & Output Settings:** Leave default (no build command needed, static edge deployment).
5. Click **"Deploy"**.
6. Within seconds, Vercel will launch your site at:
   `https://truth-lence-ai.vercel.app` (or custom name).

---

### Step 3: Connect Frontend to Backend

1. Open your live Vercel URL in your browser.
2. Click the **Gear icon (⚙️)** in the top right corner.
3. Paste your Render backend URL (e.g., `https://truthlens-backend-api.onrender.com`).
4. Click **"Test Connection"** to verify, then **"Save & Reconnect"**.
5. The top status pill will turn green: **● Render API: Connected**!

*(Note: On Render's free tier, servers sleep after 15 minutes of inactivity. When woken, the initial request takes ~45 seconds to spin up, after which it runs at full speed).*

---

## 🌟 Alternative 1: Streamlit Community Cloud (Free & Direct)

If you prefer to deploy the full-stack Streamlit app in one click:
1. Visit [share.streamlit.io](https://share.streamlit.io/).
2. Click **"New app"**, select `TusharMis/truthLence_ai`, branch `main`, main file `run.py`.
3. Under **Advanced Settings > Secrets**, paste:
   ```toml
   GEMINI_API_KEY = "your_actual_gemini_api_key_here"
   TAVILY_API_KEY = "your_actual_tavily_api_key_here"
   ```
4. Click **Deploy!**.

---

## 🐳 Alternative 2: Self-Hosted Docker Compose (VPS / Cloud VM)

Deploy directly on Ubuntu, Debian, AWS EC2, or DigitalOcean:

```bash
git clone https://github.com/TusharMis/truthLence_ai.git
cd truthLence_ai
cp .env.example .env
nano .env # Set your GEMINI_API_KEY
docker compose up -d --build
```
