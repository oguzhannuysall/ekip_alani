#!/usr/bin/env bash
# Tek komut: bağımlılıkları kurar, uygulamayı açar. (cloudflared varsa internete de açar)
cd "$(dirname "$0")"
pip install -q -r requirements.txt
if command -v cloudflared >/dev/null; then cloudflared tunnel --url http://localhost:8501 & fi
streamlit run app.py --server.address 0.0.0.0
