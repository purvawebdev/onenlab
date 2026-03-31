# Deployment Guide - Financial Reconciliation System

Complete guide for deploying to various platforms.

---

## Table of Contents

1. [Local Development](#local-development)
2. [Docker (Local)](#docker-local)
3. [Streamlit Cloud](#streamlit-cloud)
4. [Heroku](#heroku)
5. [AWS (EC2, Lambda, ECS)](#aws)
6. [Azure](#azure)
7. [Google Cloud](#google-cloud)
8. [Railway](#railway)
9. [Production Checklist](#production-checklist)

---

## Local Development

### Quick Start

```bash
# Setup
python -m venv .venv
source .venv/bin/activate  # Linux/macOS or .venv\Scripts\activate on Windows
pip install -r requirements.txt

# Option 1: Streamlit
streamlit run streamlit_app.py

# Option 2: FastAPI
uvicorn api:app --reload
```

### For both services:

Create `start.sh` (Linux/macOS):
```bash
#!/bin/bash
# Terminal 1
streamlit run streamlit_app.py &

# Terminal 2
uvicorn api:app --reload
```

Or `start.bat` (Windows):
```batch
@echo off
start cmd /k "streamlit run streamlit_app.py"
start cmd /k "uvicorn api:app --reload"
```

---

## Docker (Local)

### Single Service (Streamlit)

```bash
# Build
docker build -t reconciliation-app .

# Run
docker run -p 8501:8501 reconciliation-app

# Visit: http://localhost:8501
```

### Both Services (Recommended)

```bash
# Build and run
docker-compose up --build

# Visit:
# - Streamlit: http://localhost:8501
# - API: http://localhost:8000/docs
```

### Docker Compose in detached mode:

```bash
docker-compose up -d
docker-compose logs -f
docker-compose down
```

---

## Streamlit Cloud (FREE - Easiest)

### Prerequisites
- GitHub account
- Code pushed to GitHub repo

### Steps

1. **Push code to GitHub:**
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin https://github.com/YOU/reconciliation.git
   git push -u origin main
   ```

2. **Deploy to Streamlit Cloud:**
   - Go to https://streamlit.io/cloud
   - Click "New app"
   - Connect your GitHub repo
   - Select branch and main file: `streamlit_app.py`
   - Click "Deploy"

3. **Access your app:**
   - https://reconciliation-app.streamlit.app (or your chosen name)

### Configuration (optional `streamlit/config.toml`):

```toml
[theme]
primaryColor = "#FF6B6B"
backgroundColor = "#FFFFFF"
secondaryBackgroundColor = "#F0F2F6"
textColor = "#262730"
font = "sans serif"

[logger]
level = "info"

[client]
maxMessageSize = 200

[server]
maxUploadSize = 200
enableXsrfProtection = true
```

---

## Heroku

### Prerequisites
- Heroku account
- Heroku CLI installed

### Steps

1. **Create `Procfile`:**
   ```
   web: streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0
   ```

2. **Create `runtime.txt`:**
   ```
   python-3.11.6
   ```

3. **Create `setup.sh`:**
   ```bash
   mkdir -p ~/.streamlit/
   echo "[server]
   headless = true
   port = \$PORT
   enableXsrfProtection = false
   " > ~/.streamlit/config.toml
   ```

4. **Deploy:**
   ```bash
   heroku login
   heroku create your-app-name
   git push heroku main
   heroku open
   ```

5. **For API only (separate app):**
   ```
   # Procfile
   web: uvicorn api:app --host 0.0.0.0 --port $PORT
   ```

### Troubleshooting

```bash
# View logs
heroku logs --tail

# SSH into dyno
heroku ps:exec

# Set environment variables
heroku config:set KEY=value
```

---

## AWS

### Option A: EC2 (Virtual Machine)

1. **Launch EC2 instance (Ubuntu 22.04):**
   ```bash
   # Connect via SSH
   ssh -i your-key.pem ubuntu@your-instance-ip
   
   # Update system
   sudo apt update && sudo apt upgrade -y
   
   # Install Python & dependencies
   sudo apt install python3.11 python3.11-venv python3-pip -y
   
   # Clone repo
   git clone https://github.com/YOU/reconciliation.git
   cd reconciliation
   
   # Setup
   python3.11 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   
   # Run with Gunicorn (for production)
   pip install gunicorn
   gunicorn -w 4 -b 0.0.0.0:8000 api:app
   ```

2. **Use supervisor for process management:**
   ```
   # /etc/supervisor/conf.d/reconciliation.conf
   [program:reconciliation-api]
   directory=/home/ubuntu/reconciliation
   command=/home/ubuntu/reconciliation/venv/bin/uvicorn api:app --host 0.0.0.0 --port 8000
   autostart=true
   autorestart=true
   ```

3. **Use Nginx as reverse proxy:**
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;
       
       location / {
           proxy_pass http://127.0.0.1:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
       }
   }
   ```

### Option B: AWS Lambda + API Gateway

1. **Package for Lambda:**
   ```bash
   pip install python-lambda
   python-lambda init -n reconciliation
   ```

2. **Update `config.yaml` and `lambda_function.py`**

3. **Deploy:**
   ```bash
   python-lambda deploy -s production
   ```

### Option C: AWS ECS (Container Service)

1. **Build Docker image:**
   ```bash
   docker build -t reconciliation:latest .
   docker tag reconciliation:latest YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/reconciliation:latest
   docker push YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/reconciliation:latest
   ```

2. **Create ECS task definition and service** via AWS Console

---

## Azure

### Option A: Azure App Service

1. **Create via Azure CLI:**
   ```bash
   az login
   az group create -n reconciliation-rg -l eastus
   az appservice plan create -n reconciliation-plan -g reconciliation-rg --sku B1
   az webapp create -n reconciliation-app -g reconciliation-rg -p reconciliation-plan --runtime "python:3.11"
   ```

2. **Deploy:**
   ```bash
   az webapp deployment source config-zip -g reconciliation-rg -n reconciliation-app --src reconciliation.zip
   ```

### Option B: Azure Container Instances

```bash
az container create \
  --resource-group reconciliation-rg \
  --name reconciliation-app \
  --image YOUR_ACR.azurecr.io/reconciliation:latest \
  --ports 8501 8000 \
  --environment-variables API_HOST=0.0.0.0
```

---

## Google Cloud

### Option A: Cloud Run

```bash
# Build and push to Container Registry
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/reconciliation

# Deploy
gcloud run deploy reconciliation \
  --image gcr.io/YOUR_PROJECT_ID/reconciliation \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --port 8501
```

### Option B: App Engine

1. **Create `app.yaml`:**
   ```yaml
   runtime: python311
   entrypoint: streamlit run streamlit_app.py
   env: flex
   
   env_variables:
     PORT: 8501
   ```

2. **Deploy:**
   ```bash
   gcloud app deploy
   ```

---

## Railway

1. **Connect GitHub repo:** https://railway.app
2. **Select Python environment**
3. **Set start command:**
   ```
   streamlit run streamlit_app.py --server.port=$PORT
   ```
4. **Auto-deploys on git push**

---

## Production Checklist

### Security
- [ ] Enable HTTPS/SSL
- [ ] Set up authentication (if needed)
- [ ] Configure CORS properly
- [ ] Add rate limiting
- [ ] Implement API key authentication
- [ ] Use environment variables for secrets

### Performance
- [ ] Enable caching
- [ ] Use CDN for static files
- [ ] Database indexing (if using DB)
- [ ] Load testing
- [ ] Set up monitoring/logging

### Monitoring
- [ ] Application error tracking (Sentry, Datadog)
- [ ] Performance monitoring (New Relic, CloudWatch)
- [ ] Log aggregation (ELK, Splunk)
- [ ] Uptime monitoring (UptimeRobot, Pingdom)

### Backup & Recovery
- [ ] Database backups
- [ ] Configuration backups
- [ ] Disaster recovery plan
- [ ] Version control

### Maintenance
- [ ] Automated dependency updates
- [ ] Security patching schedule
- [ ] Regular code reviews
- [ ] Documentation updates

### Configuration

Create `.env` file (never commit):
```
DATABASE_URL=postgresql://user:pass@host/db
API_SECRET_KEY=your-secret-key-here
LOG_LEVEL=info
ENVIRONMENT=production
```

Update [models.py](models.py) to load from environment:
```python
import os
from dotenv import load_dotenv

load_dotenv()
SECRET_KEY = os.getenv('API_SECRET_KEY')
```

### Logging Configuration

Add to `api.py`:
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
```

---

## SSL/TLS Certificate

### Let's Encrypt (Free)

```bash
# On Ubuntu with Nginx
sudo certbot certonly --nginx -d your-domain.com
sudo systemctl restart nginx
```

### Auto-renewal

```bash
sudo systemctl enable certbot.timer
```

---

## Scaling

### Horizontal Scaling

**Docker Swarm:**
```bash
docker swarm init
docker service create --replicas 3 -p 8501:8501 reconciliation:latest
```

**Kubernetes:**
```bash
kubectl create deployment reconciliation --image=reconciliation:latest --replicas=3
kubectl expose deployment reconciliation --port=8501 --type=LoadBalancer
```

### Vertical Scaling

Increase server CPU/RAM based on monitoring data.

---

## Post-Deployment

1. **Health monitoring:**
   ```bash
   curl https://your-domain.com/health
   ```

2. **Log monitoring:**
   ```bash
   tail -f /var/log/app.log
   ```

3. **Performance testing:**
   ```bash
   ab -n 1000 -c 10 https://your-domain.com/
   ```

4. **Update documentation** with deployment URL and access instructions

---

## Quick Deployment Commands

```bash
# Streamlit Cloud (easiest)
# Push to GitHub → Deploy from https://streamlit.io/cloud

# Heroku
heroku create app-name
git push heroku main

# Docker (local or any cloud)
docker-compose up --build

# AWS EC2
ssh -i key.pem ubuntu@ip
# Then install and run

# Google Cloud Run
gcloud run deploy reconciliation --image gcr.io/PROJECT/reconciliation
```

---

For more help, see `WEB_APP_GUIDE.md` and `QUICK_START.md`.
