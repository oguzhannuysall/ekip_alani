@echo off
cd /d "%~dp0"
pip install -q -r requirements.txt
where cloudflared >nul 2>nul && start "" cloudflared tunnel --url http://localhost:8501
streamlit run app.py --server.address 0.0.0.0
