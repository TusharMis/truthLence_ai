# 🚀 TruthLens AI — Deployment Guide

This guide details the fastest and most reliable ways to deploy **TruthLens AI** into production.

---

## 🌟 Option 1: Streamlit Community Cloud (Recommended & 100% Free)

Since TruthLens AI is built with Streamlit and your code is already on GitHub at `https://github.com/TusharMis/truthLence_ai`, **Streamlit Community Cloud** is the simplest and best deployment option.

### Steps:
1. **Sign in to Streamlit Community Cloud:**
   - Visit [share.streamlit.io](https://share.streamlit.io/) and click **"Continue with GitHub"**.

2. **Deploy New App:**
   - Click the **"New app"** button.
   - Fill in the repository details:
     - **Repository:** `TusharMis/truthLence_ai`
     - **Branch:** `main`
     - **Main file path:** `run.py` (or `app.py`)
     - **App URL:** Choose a custom subdomain (e.g., `truthlens-ai.streamlit.app`)

3. **Configure Secrets (Crucial Step):**
   - Click **"Advanced settings..."** before deploying (or go to app **Settings > Secrets**).
   - Enter your API keys in TOML format:
     ```toml
     GEMINI_API_KEY = "your_actual_gemini_api_key_here"
     TAVILY_API_KEY = "your_actual_tavily_api_key_here"  # Optional: falls back to DuckDuckGo
     ```
   - Click **Save**.

4. **Deploy:**
   - Click **"Deploy!"**.
   - Streamlit will install dependencies from `requirements.txt` and launch your app.
   - Any future `git push` to `main` will automatically trigger a zero-downtime redeploy.

---

## 🐳 Option 2: Hugging Face Spaces (Free Cloud AI Hosting)

Hugging Face Spaces offers free cloud hosting with GPU/CPU tiers, perfectly suited for AI agent apps.

### Steps:
1. Go to [huggingface.co/spaces](https://huggingface.co/spaces) and click **"Create new Space"**.
2. **Space Name:** `TruthLens-AI`
3. **Select SDK:** Choose **Streamlit** (or **Docker**).
4. Connect or push your GitHub repository:
   - If using Streamlit SDK: set app file to `run.py`.
5. Under **Settings > Variables and secrets**:
   - Add Secret: `GEMINI_API_KEY` = your Gemini API key.
   - Add Secret: `TAVILY_API_KEY` = your Tavily API key.
6. Hugging Face builds and deploys your app with a public `*.hf.space` link.

---

## ⚡ Option 3: Render (Web Service via Docker or Python)

Render allows easy hosting with automated GitHub builds.

### Steps:
1. Go to [dashboard.render.com](https://dashboard.render.com/) and click **"New +" > "Web Service"**.
2. Connect your GitHub repository `TusharMis/truthLence_ai`.
3. Choose deployment method:
   - **Environment:** `Docker` (Render will automatically detect `Dockerfile`)
   - OR **Environment:** `Python 3`
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `streamlit run run.py --server.port=$PORT --server.address=0.0.0.0`
4. Under **Environment Variables**:
   - `GEMINI_API_KEY`: `your_key`
   - `TAVILY_API_KEY`: `your_key`
   - `STREAMLIT_SERVER_PORT`: `10000` (or leave default for Render to supply `$PORT`)
5. Click **"Create Web Service"**.

---

## 📦 Option 4: Self-Hosted Server / VPS (Docker Compose)

Deploy onto any Ubuntu, Debian, AWS EC2, GCP Compute Engine, or DigitalOcean Droplet using the pre-configured `Dockerfile` and `docker-compose.yml`.

### Steps:
1. **Clone repository on your server:**
   ```bash
   git clone https://github.com/TusharMis/truthLence_ai.git
   cd truthLence_ai
   ```

2. **Configure Environment Variables:**
   ```bash
   cp .env.example .env
   nano .env
   ```
   Add your real keys:
   ```env
   GEMINI_API_KEY=AIzaSy...
   TAVILY_API_KEY=tvly-...
   ```

3. **Build & Start with Docker Compose:**
   ```bash
   docker compose up -d --build
   ```

4. **Verify Container Health:**
   ```bash
   docker ps
   curl -I http://localhost:8501/_stcore/health
   ```

5. **(Optional) Configure Nginx Reverse Proxy with HTTPS (Certbot/Let's Encrypt):**
   ```nginx
   server {
       server_name truthlens.yourdomain.com;

       location / {
           proxy_pass http://localhost:8501;
           proxy_http_version 1.1;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection "upgrade";
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
           proxy_read_timeout 86400;
       }
   }
   ```
   Run `sudo certbot --nginx -d truthlens.yourdomain.com` for free automatic SSL.
