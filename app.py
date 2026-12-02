"""Ekip Çalışma Alanı v8.0 - Discord/WhatsApp Web Arayüzü, Genel Karşılama Ekranı,
Gruplanmış Mesaj Akışı, WebRTC Ses Kanalları (PTT + Dinleyici Modu),
TR Saati (UTC+3), Emoji Tepkileri, Sesli Mesaj, Görev Panosu, Anketler, Notlar, Dosyalar ve Temalar.

Ortam değişkenleri: DATA_DIR, ADMIN_USERS (virgülle kullanıcı adları), TURN_URL / TURN_USER / TURN_PASS,
                    MAX_UPLOAD_MB (varsayılan 25), GROUP_QUOTA_MB (varsayılan 500).
"""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import shutil
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st
import streamlit.components.v1 as components

# =====================================================================
# SABİTLER & YAPILANDIRMA
# =====================================================================
DATA = Path(os.environ.get("DATA_DIR", "data"))
UP = DATA / "uploads"
BK = DATA / "backups"
for d in (DATA, UP, BK):
    d.mkdir(parents=True, exist_ok=True)
DB = DATA / "ekip2.db"
TR_TZ = timezone(timedelta(hours=3))

ADMIN_USERS = {x.strip().lower() for x in os.environ.get("ADMIN_USERS", "").split(",") if x.strip()}
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "25"))
GROUP_QUOTA_MB = int(os.environ.get("GROUP_QUOTA_MB", "500"))
SESSION_DAYS = 7
PBKDF2_ITERS = 600_000
VOICE_TTL = 90  # saniye: ping gelmeyen ses üyeleri listeden düşer
BLOCKED_EXTS = {".exe", ".bat", ".cmd", ".msi", ".scr", ".com", ".vbs", ".ps1", ".html", ".htm", ".svg"}

GROUP_ICONS = ["⚡", "🚀", "🎮", "💻", "🎯", "🔥", "🛡️", "🎨", "📚", "🏆"]

THEMES = {
    "aurora": {
        "label": "🌌 Aurora Gece (Varsayılan)",
        "bg_grad": "linear-gradient(125deg, #080b11 0%, #0f1629 25%, #0a1b23 52%, #16112a 78%, #080b11 100%)",
        "sidebar": "rgba(14, 16, 23, 0.97)",
        "surface": "rgba(22, 25, 35, 0.88)",
        "card": "rgba(28, 32, 45, 0.92)",
        "hover": "rgba(45, 52, 72, 0.80)",
        "accent": "#5865f2",
        "accent_hover": "#4752c4",
        "accent_rgb": "88, 101, 242",
        "pill_text": "#c7d2fe",
        "wp_mine": "#0b4f4a",
        "wp_mine_border": "#127068",
        "wp_other": "#1e2330",
    },
    "emerald": {
        "label": "🌲 Zümrüt Orman",
        "bg_grad": "linear-gradient(125deg, #060d0a 0%, #0b1f17 28%, #091a1d 55%, #0f2419 80%, #060d0a 100%)",
        "sidebar": "rgba(11, 20, 16, 0.97)",
        "surface": "rgba(17, 30, 24, 0.88)",
        "card": "rgba(22, 38, 31, 0.92)",
        "hover": "rgba(34, 58, 47, 0.80)",
        "accent": "#10b981",
        "accent_hover": "#059669",
        "accent_rgb": "16, 185, 129",
        "pill_text": "#a7f3d0",
        "wp_mine": "#0d4a3a",
        "wp_mine_border": "#15735a",
        "wp_other": "#162620",
    },
    "sunset": {
        "label": "🌅 Cyber Gün Batımı",
        "bg_grad": "linear-gradient(125deg, #0e0812 0%, #221029 28%, #26121d 55%, #190e26 80%, #0e0812 100%)",
        "sidebar": "rgba(20, 13, 24, 0.97)",
        "surface": "rgba(31, 20, 36, 0.88)",
        "card": "rgba(41, 26, 47, 0.92)",
        "hover": "rgba(64, 40, 72, 0.80)",
        "accent": "#f97316",
        "accent_hover": "#ea580c",
        "accent_rgb": "249, 115, 22",
        "pill_text": "#fed7aa",
        "wp_mine": "#59253a",
        "wp_mine_border": "#833454",
        "wp_other": "#27192e",
    },
    "ocean": {
        "label": "🌊 Derin Okyanus",
        "bg_grad": "linear-gradient(125deg, #050a12 0%, #0a192f 28%, #072233 55%, #0c1d36 80%, #050a12 100%)",
        "sidebar": "rgba(10, 18, 30, 0.97)",
        "surface": "rgba(15, 28, 46, 0.88)",
        "card": "rgba(20, 36, 58, 0.92)",
        "hover": "rgba(32, 56, 88, 0.80)",
        "accent": "#0ea5e9",
        "accent_hover": "#0284c7",
        "accent_rgb": "14, 165, 233",
        "pill_text": "#bae6fd",
        "wp_mine": "#0c4a6e",
        "wp_mine_border": "#0369a1",
        "wp_other": "#15253b",
    },
    "amber": {
        "label": "☕ Sıcak Kehribar",
        "bg_grad": "linear-gradient(125deg, #0d0a08 0%, #1f1710 28%, #241911 55%, #1a130d 80%, #0d0a08 100%)",
        "sidebar": "rgba(20, 16, 12, 0.97)",
        "surface": "rgba(30, 24, 18, 0.88)",
        "card": "rgba(40, 32, 24, 0.92)",
        "hover": "rgba(62, 49, 37, 0.80)",
        "accent": "#eab308",
        "accent_hover": "#ca8a04",
        "accent_rgb": "234, 179, 8",
        "pill_text": "#fef08a",
        "wp_mine": "#4a3712",
        "wp_mine_border": "#71531a",
        "wp_other": "#261f18",
    },
    "sakura": {
        "label": "🌸 Sakura Gece",
        "bg_grad": "linear-gradient(125deg, #10080d 0%, #24101c 28%, #1d1126 55%, #261220 80%, #10080d 100%)",
        "sidebar": "rgba(22, 13, 19, 0.97)",
        "surface": "rgba(34, 20, 29, 0.88)",
        "card": "rgba(44, 26, 38, 0.92)",
        "hover": "rgba(68, 40, 58, 0.80)",
        "accent": "#ec4899",
        "accent_hover": "#db2777",
        "accent_rgb": "236, 72, 153",
        "pill_text": "#fbcfe8",
        "wp_mine": "#571b3c",
        "wp_mine_border": "#832759",
        "wp_other": "#291823",
    },
}

st.set_page_config(
    page_title="Ekip Alanı",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)


def render_html(markup: str):
    """Satır başı boşluklarını temizleyerek Markdown'ın HTML'i kod bloğu sanmasını önler."""
    clean = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)


def inject_theme_css(theme_key: str):
    t = THEMES.get(theme_key, THEMES["aurora"])
    rgb = t["accent_rgb"]
    render_html(f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    :root {{
      --bg-sidebar: {t['sidebar']};
      --bg-surface: {t['surface']};
      --bg-card: {t['card']};
      --bg-hover: {t['hover']};
      --border: rgba(255, 255, 255, 0.08);
      --border-strong: rgba(255, 255, 255, 0.14);
      --text-main: #f1f5f9;
      --text-muted: #94a3b8;
      --accent: {t['accent']};
      --accent-hover: {t['accent_hover']};
      --accent-soft: rgba({rgb}, 0.20);
      --accent-border: rgba({rgb}, 0.42);
      --pill-text: {t['pill_text']};
      --wp-mine: {t['wp_mine']};
      --wp-mine-border: {t['wp_mine_border']};
      --wp-other: {t['wp_other']};
      --green: #22c55e;
      --red: #ef4444;
    }}

    @keyframes auroraFlow {{
      0%   {{ background-position: 0% 50%; }}
      50%  {{ background-position: 100% 50%; }}
      100% {{ background-position: 0% 50%; }}
    }}

    html, body, [class*="css"] {{
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
      color: var(--text-main);
    }}

    .stApp, [data-testid="stAppViewContainer"] {{
      background: {t['bg_grad']} !important;
      background-size: 320% 320% !important;
      animation: auroraFlow 24s ease-in-out infinite !important;
      color: var(--text-main) !important;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .stApp, [data-testid="stAppViewContainer"] {{ animation: none !important; }}
    }}

    /* --- STREAMLIT ÜST BAR ÇAKIŞMA ÇÖZÜMÜ --- */
    [data-testid="stDecoration"] {{ display: none !important; }}
    footer, #MainMenu, [data-testid="stDeployButton"], .stDeployButton {{ display: none !important; visibility: hidden !important; }}
    [data-testid="stHeader"] {{
      background: rgba(9, 12, 18, 0.72) !important;
      backdrop-filter: blur(12px) !important;
      border-bottom: 1px solid rgba(255, 255, 255, 0.06) !important;
      height: 3.1rem !important;
      z-index: 999 !important;
    }}
    [data-testid="stToolbar"] {{ top: 0.35rem !important; right: 0.75rem !important; }}
    .block-container {{
      padding-top: 4.1rem !important;
      padding-bottom: 2rem !important;
      padding-left: 1.4rem !important;
      padding-right: 1.4rem !important;
      max-width: 1420px !important;
    }}

    /* --- DISCORD TARZI SOL MENÜ --- */
    [data-testid="stSidebar"] {{
      background: var(--bg-sidebar) !important;
      backdrop-filter: blur(18px);
      border-right: 1px solid var(--border) !important;
    }}
    [data-testid="stSidebar"] > div:first-child {{ padding-top: 0.45rem !important; }}
    [data-testid="stSidebar"] * {{ color: var(--text-main); }}
    [data-testid="stSidebar"] .stButton > button {{
      justify-content: flex-start !important;
      padding: 0.5rem 0.85rem !important;
      background: transparent !important;
      border: 1px solid transparent !important;
      color: #cbd5e1 !important;
      font-size: 0.9rem !important;
      font-weight: 500 !important;
      border-radius: 9px !important;
      min-height: 2.3rem !important;
    }}
    [data-testid="stSidebar"] .stButton > button:hover {{ background: rgba(255, 255, 255, 0.07) !important; color: #ffffff !important; }}
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {{
      background: var(--accent-soft) !important;
      border-left: 3px solid var(--accent) !important;
      color: #ffffff !important;
      font-weight: 600 !important;
    }}

    /* --- INPUT & SELECT --- */
    input, textarea, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea, [data-baseweb="select"] > div {{
      background-color: rgba(14, 17, 25, 0.92) !important;
      color: var(--text-main) !important;
      border-color: var(--border-strong) !important;
      border-radius: 10px !important;
    }}
    input::placeholder, textarea::placeholder {{ color: #64748b !important; }}
    label, .stTextInput label, .stSelectbox label, .stTextArea label, .stDateInput label {{
      color: var(--text-muted) !important;
      font-size: 0.81rem !important;
    }}

    /* --- BUTONLAR --- */
    .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] > button {{
      border-radius: 9px !important;
      font-weight: 500 !important;
      border: 1px solid var(--border-strong) !important;
      background-color: var(--bg-card) !important;
      color: var(--text-main) !important;
      transition: all 0.15s ease !important;
    }}
    .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover, [data-testid="stPopover"] > button:hover {{
      background-color: var(--bg-hover) !important;
      border-color: rgba(255, 255, 255, 0.24) !important;
    }}
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
      background-color: var(--accent) !important;
      border-color: var(--accent) !important;
      color: #ffffff !important;
    }}
    .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{ background-color: var(--accent-hover) !important; }}

    /* --- KARTLAR & KONTEYNERLER --- */
    [data-testid="stVerticalBlockBorderWrapper"] {{
      background: var(--bg-surface) !important;
      backdrop-filter: blur(12px);
      border: 1px solid var(--border) !important;
      border-radius: 14px !important;
    }}
    [data-testid="stExpander"] {{ background: var(--bg-card) !important; border: 1px solid var(--border) !important; border-radius: 10px !important; }}

    /* --- ALT CHAT INPUT --- */
    [data-testid="stBottom"], [data-testid="stBottom"] > div {{ background: transparent !important; }}
    [data-testid="stChatInput"] {{
      background: rgba(20, 24, 34, 0.96) !important;
      backdrop-filter: blur(16px);
      border: 1px solid var(--border-strong) !important;
      border-radius: 14px !important;
      box-shadow: 0 8px 28px rgba(0, 0, 0, 0.4);
    }}
    [data-testid="stChatInput"] textarea {{ color: var(--text-main) !important; }}

    /* --- ÜST KANAL BAŞLIĞI --- */
    .channel-bar {{
      display: flex; justify-content: space-between; align-items: center;
      padding: 10px 16px; background: var(--bg-surface); backdrop-filter: blur(14px);
      border: 1px solid var(--border); border-radius: 12px; margin-bottom: 10px;
    }}
    .channel-title {{ display: flex; align-items: center; gap: 9px; min-width: 0; }}
    .channel-hash {{ color: var(--accent); font-size: 1.2rem; font-weight: 700; }}
    .channel-bar h2 {{ margin: 0; font-size: 1.05rem; font-weight: 700; color: var(--text-main); white-space: nowrap; }}
    .channel-sub {{
      font-size: 0.79rem; color: var(--text-muted); margin-left: 6px; padding-left: 10px;
      border-left: 1px solid var(--border-strong); white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }}
    .pill {{
      display: inline-flex; align-items: center; gap: 5px;
      background: var(--accent-soft); color: var(--pill-text); border: 1px solid var(--accent-border);
      padding: 3px 10px; border-radius: 999px; font-size: 0.76rem; font-weight: 600; white-space: nowrap;
    }}
    .pill-live {{ background: rgba(34, 197, 94, 0.16); color: #86efac; border-color: rgba(34, 197, 94, 0.36); }}

    /* --- KARŞILAMA & REHBER KARTLARI --- */
    .hero-box {{
      background: linear-gradient(135deg, var(--accent-soft) 0%, var(--bg-surface) 72%);
      border: 1px solid var(--accent-border); border-radius: 18px; padding: 22px 26px; margin-bottom: 14px;
    }}
    .hero-badge {{
      display: inline-flex; align-items: center; gap: 6px; font-size: 0.74rem; font-weight: 700;
      text-transform: uppercase; letter-spacing: 0.06em; color: var(--pill-text);
      background: var(--accent-soft); border: 1px solid var(--accent-border);
      padding: 4px 11px; border-radius: 999px; margin-bottom: 10px;
    }}
    .hero-title {{ font-size: 1.5rem; font-weight: 800; color: #f8fafc; margin: 0 0 6px; line-height: 1.25; }}
    .hero-desc {{ font-size: 0.92rem; color: #cbd5e1; margin: 0; line-height: 1.55; max-width: 820px; }}
    .step-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 14px; }}
    .step-card {{
      background: var(--bg-surface); border: 1px solid var(--border); border-radius: 14px; padding: 15px 16px;
    }}
    .step-num {{
      width: 26px; height: 26px; border-radius: 8px; background: var(--accent); color: #fff;
      font-weight: 800; font-size: 0.82rem; display: inline-flex; align-items: center; justify-content: center;
      margin-bottom: 8px;
    }}
    .step-title {{ font-size: 0.94rem; font-weight: 700; color: #f8fafc; margin-bottom: 4px; }}
    .step-text {{ font-size: 0.81rem; color: var(--text-muted); line-height: 1.48; }}
    .feat-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 8px; }}
    .feat-card {{
      background: var(--bg-card); border: 1px solid var(--border); border-radius: 12px; padding: 13px 14px;
    }}
    .feat-head {{ font-size: 0.89rem; font-weight: 700; color: #f1f5f9; margin-bottom: 4px; }}
    .feat-body {{ font-size: 0.79rem; color: var(--text-muted); line-height: 1.45; }}

    /* --- DUYURU & YANITLAMA --- */
    .notice-bar {{
      background: rgba(245, 158, 11, 0.11); border: 1px solid rgba(245, 158, 11, 0.28);
      color: #fde68a; padding: 9px 14px; border-radius: 10px; font-size: 0.84rem; margin-bottom: 10px;
    }}
    .reply-banner {{
      background: var(--accent-soft); border-left: 3px solid var(--accent);
      padding: 8px 12px; border-radius: 8px; font-size: 0.82rem; color: #e2e8f0;
    }}

    /* --- SIDEBAR KANAL BAŞLIKLARI & SES ÜYELERİ --- */
    .sb-cat {{
      font-size: 0.71rem; color: #94a3b8; font-weight: 700; margin: 14px 4px 6px;
      letter-spacing: 0.07em; text-transform: uppercase; border-bottom: 1px solid rgba(255,255,255,0.05);
      padding-bottom: 4px;
    }}
    .vc-occ-list {{
      margin: -2px 0 6px 14px; padding-left: 10px; border-left: 2px solid rgba(34, 197, 94, 0.35);
      display: flex; flex-direction: column; gap: 4px;
    }}
    .vc-occ-item {{ display: flex; align-items: center; gap: 7px; font-size: 0.78rem; color: #cbd5e1; }}
    .vc-occ-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 6px #22c55e; flex-shrink: 0; }}

    /* --- ALT KULLANICI KARTI --- */
    .user-panel {{
      display: flex; align-items: center; gap: 10px; padding: 9px 10px;
      background: rgba(10, 12, 18, 0.88); border: 1px solid var(--border); border-radius: 11px; margin: 6px 0 8px;
    }}
    .avatar-wrap {{ position: relative; width: 34px; height: 34px; flex-shrink: 0; }}
    .avatar-circle {{
      width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
      font-weight: 700; font-size: 0.85rem; color: #090c12;
    }}
    .dot-on, .dot-off {{ position: absolute; bottom: -1px; right: -1px; width: 11px; height: 11px; border-radius: 50%; border: 2px solid #0f1118; }}
    .dot-on  {{ background: #22c55e; }}
    .dot-off {{ background: #64748b; }}

    /* --- GRUPLANMIŞ & SADE SOHBET ALANI --- */
    .chat-canvas {{
      display: flex; flex-direction: column; gap: 0px; padding: 8px 8px;
      background-image: radial-gradient(rgba(255, 255, 255, 0.032) 1px, transparent 1px);
      background-size: 24px 24px; border-radius: 10px; min-height: 440px;
    }}
    .date-sep {{ display: flex; justify-content: center; margin: 12px 0 8px; }}
    .date-sep span {{
      background: rgba(14, 18, 28, 0.92); border: 1px solid var(--border); color: #94a3b8;
      font-size: 0.72rem; font-weight: 600; padding: 3px 13px; border-radius: 999px;
    }}
    .msg-row {{ display: flex; align-items: flex-end; gap: 8px; width: 100%; margin-top: 10px; }}
    .msg-row.grouped {{ margin-top: 3px; }}
    .msg-row.mine  {{ justify-content: flex-end; }}
    .msg-row.other {{ justify-content: flex-start; }}
    .msg-avatar {{
      width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
      font-weight: 700; font-size: 0.8rem; color: #090c12; flex-shrink: 0; margin-bottom: 2px;
    }}
    .msg-avatar-spacer {{ width: 32px; flex-shrink: 0; }}
    .msg-bubble {{
      max-width: 72%; min-width: 110px; padding: 7px 12px 6px 12px; border-radius: 14px;
      word-wrap: break-word; overflow-wrap: break-word; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.22);
    }}
    .msg-bubble.mine {{ background: var(--wp-mine); border: 1px solid var(--wp-mine-border); border-bottom-right-radius: 4px; }}
    .msg-bubble.mine.grouped {{ border-top-right-radius: 6px; }}
    .msg-bubble.other {{ background: var(--wp-other); border: 1px solid var(--border-strong); border-bottom-left-radius: 4px; }}
    .msg-bubble.other.grouped {{ border-top-left-radius: 6px; }}
    .msg-author {{ font-size: 0.76rem; font-weight: 700; margin-bottom: 3px; line-height: 1.2; }}
    .msg-quote {{
      background: rgba(0, 0, 0, 0.26); border-left: 3px solid var(--accent); border-radius: 6px;
      padding: 4px 8px; margin-bottom: 6px; font-size: 0.78rem; color: #cbd5e1;
    }}
    .msg-body {{ font-size: 0.92rem; line-height: 1.45; color: #f8fafc; }}
    .msg-body a {{ color: #60a5fa; text-decoration: underline; }}
    .mention {{ background: var(--accent-soft); color: var(--pill-text); padding: 1px 5px; border-radius: 5px; font-weight: 600; }}
    .chat-img {{ max-width: 285px; max-height: 245px; border-radius: 9px; margin-top: 6px; display: block; border: 1px solid rgba(255, 255, 255, 0.12); }}
    .chat-audio {{ margin-top: 6px; width: 245px; height: 36px; border-radius: 8px; }}
    .chat-file-chip {{
      display: inline-flex; align-items: center; gap: 6px; margin-top: 6px; padding: 5px 10px;
      background: rgba(0, 0, 0, 0.28); border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 8px;
      font-size: 0.8rem; color: #e2e8f0;
    }}
    .msg-reacts {{ display: flex; flex-wrap: wrap; gap: 5px; margin-top: 5px; }}
    .react-chip {{
      background: rgba(15, 23, 42, 0.55); border: 1px solid rgba(255, 255, 255, 0.14);
      border-radius: 999px; padding: 1px 7px; font-size: 0.74rem; color: #e2e8f0;
    }}
    .msg-foot {{ display: flex; justify-content: flex-end; align-items: center; gap: 4px; font-size: 0.67rem; color: rgba(241, 245, 249, 0.55); margin-top: 3px; }}
    .ticks {{ color: #38bdf8; font-weight: 700; letter-spacing: -2px; margin-right: 2px; }}

    /* --- SAĞ ÜYE PANELİ --- */
    .m-sec {{ font-size: 0.7rem; font-weight: 700; color: #64748b; letter-spacing: 0.06em; text-transform: uppercase; margin: 10px 0 6px; }}
    .m-row {{ display: flex; align-items: center; gap: 9px; padding: 6px 7px; border-radius: 8px; transition: background 0.15s; }}
    .m-row:hover {{ background: rgba(255, 255, 255, 0.05); }}
    .m-name {{ font-size: 0.84rem; font-weight: 600; color: #e2e8f0; line-height: 1.2; }}
    .m-sub  {{ font-size: 0.72rem; color: #94a3b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 140px; }}

    /* --- GÖREV ETİKETLERİ & KPI --- */
    .tag-high {{ background: rgba(239,68,68,.18); color: #fca5a5; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 600; }}
    .tag-mid  {{ background: rgba(245,158,11,.18); color: #fcd34d; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 600; }}
    .tag-low  {{ background: rgba(16,185,129,.18); color: #6ee7b7; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 600; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }}
    .kpi-box  {{ background: var(--bg-surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }}
    .kpi-title {{ font-size: 0.74rem; color: var(--text-muted); font-weight: 500; }}
    .kpi-num   {{ font-size: 1.35rem; font-weight: 700; color: var(--text-main); margin-top: 2px; }}
    .kpi-sub   {{ font-size: 0.74rem; color: var(--text-muted); margin-top: 2px; }}

    @media (max-width: 820px) {{
      .block-container {{ padding-top: 3.9rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; }}
      .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
      .step-grid, .feat-grid {{ grid-template-columns: 1fr; }}
      .msg-bubble {{ max-width: 88%; }}
      .channel-sub {{ display: none; }}
    }}
    </style>
    """)


# =====================================================================
# VERİTABANI KATMANI
# =====================================================================
def conn():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=15000")
    return c


def q(sql, a=(), one=False, w=False):
    c = conn()
    try:
        cur = c.execute(sql, a)
        if w:
            c.commit()
            return cur.lastrowid
        r = cur.fetchall()
        return (r[0] if r else None) if one else r
    finally:
        c.close()


def today_tr():
    return datetime.now(TR_TZ).date()


def backup_db(dst: Path):
    """WAL modunda bile tutarlı yedek (sqlite backup API)."""
    src = sqlite3.connect(DB, timeout=15)
    out = sqlite3.connect(dst)
    try:
        with out:
            src.backup(out)
    finally:
        out.close()
        src.close()


@st.cache_resource
def init_db_v8():
    c = conn()
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, pw TEXT, salt TEXT,
        created REAL, last_seen REAL DEFAULT 0, status_text TEXT DEFAULT '', theme TEXT DEFAULT 'aurora'
    );
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid INTEGER, expires REAL);
    CREATE TABLE IF NOT EXISTS groups(
        id INTEGER PRIMARY KEY, name TEXT, code TEXT UNIQUE, owner INTEGER,
        created REAL, notice TEXT DEFAULT '', icon TEXT DEFAULT '⚡'
    );
    CREATE TABLE IF NOT EXISTS members(gid INTEGER, uid INTEGER, PRIMARY KEY(gid, uid));
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY, gid INTEGER, uid INTEGER, text TEXT, ts REAL,
        reply_to INTEGER DEFAULT NULL, file_id INTEGER DEFAULT NULL
    );
    CREATE TABLE IF NOT EXISTS message_reactions(
        mid INTEGER, uid INTEGER, emoji TEXT, PRIMARY KEY(mid, uid, emoji)
    );
    CREATE TABLE IF NOT EXISTS tasks(
        id INTEGER PRIMARY KEY, gid INTEGER, title TEXT, due TEXT,
        status TEXT DEFAULT 'todo', assignee INTEGER, uid INTEGER, ts REAL, priority TEXT DEFAULT 'mid'
    );
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, gid INTEGER, title TEXT, body TEXT, uid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, gid INTEGER, name TEXT, path TEXT, size INTEGER, uid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS polls(id INTEGER PRIMARY KEY, gid INTEGER, question TEXT, uid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS poll_options(id INTEGER PRIMARY KEY, pid INTEGER, text TEXT);
    CREATE TABLE IF NOT EXISTS poll_votes(pid INTEGER, uid INTEGER, oid INTEGER, PRIMARY KEY(pid, uid));
    CREATE TABLE IF NOT EXISTS voice_channels(
        id INTEGER PRIMARY KEY, gid INTEGER, name TEXT, user_limit INTEGER DEFAULT 0, created REAL
    );
    CREATE TABLE IF NOT EXISTS voice_presence(
        gid INTEGER, uid INTEGER, vc_id INTEGER, peer_id TEXT, joined_at REAL, last_ping REAL,
        PRIMARY KEY(gid, uid)
    );
    """)
    migrations = (
        "ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'mid'",
        "ALTER TABLE groups ADD COLUMN notice TEXT DEFAULT ''",
        "ALTER TABLE groups ADD COLUMN icon TEXT DEFAULT '⚡'",
        "ALTER TABLE users ADD COLUMN last_seen REAL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN status_text TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN theme TEXT DEFAULT 'aurora'",
        "ALTER TABLE users ADD COLUMN iters INTEGER DEFAULT 200000",
        "ALTER TABLE messages ADD COLUMN reply_to INTEGER DEFAULT NULL",
        "ALTER TABLE messages ADD COLUMN file_id INTEGER DEFAULT NULL",
    )
    for sql in migrations:
        try:
            c.execute(sql)
        except sqlite3.OperationalError:
            pass
    c.executescript("""
    CREATE INDEX IF NOT EXISTS idx_msg_gid_id ON messages(gid, id);
    CREATE INDEX IF NOT EXISTS idx_react_mid ON message_reactions(mid);
    CREATE INDEX IF NOT EXISTS idx_tasks_gid ON tasks(gid, status);
    CREATE INDEX IF NOT EXISTS idx_members_uid ON members(uid);
    CREATE INDEX IF NOT EXISTS idx_files_gid ON files(gid);
    CREATE INDEX IF NOT EXISTS idx_notes_gid ON notes(gid);
    CREATE INDEX IF NOT EXISTS idx_polls_gid ON polls(gid);
    CREATE INDEX IF NOT EXISTS idx_vp_gid ON voice_presence(gid);
    """)
    c.execute("DELETE FROM sessions WHERE expires < ? OR length(token) != 64", (time.time(),))
    c.commit()
    c.close()

    day = BK / f"ekip-{today_tr().isoformat()}.db"
    if DB.exists() and not day.exists():
        backup_db(day)
        for old in sorted(BK.glob("ekip-*.db"))[:-7]:
            old.unlink(missing_ok=True)
    return True


init_db_v8()

# =====================================================================
# YARDIMCI FONKSİYONLAR
# =====================================================================
PALETTE = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#2dd4bf", "#818cf8"]
URL_RE = re.compile(r"(https?://[^\s<>\"']+)")
MENTION_RE = re.compile(r"(?<!\w)@([A-Za-z0-9_çğıöşüÇĞİÖŞÜ]{2,24})")
NAME_RE = re.compile(r"^[A-Za-z0-9_çğıöşüÇĞİÖŞÜ]{2,24}$")
IMG_EXTS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
AUDIO_EXTS = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".webm": "audio/webm", ".m4a": "audio/mp4"}
REACTION_EMOJIS = ["👍", "❤️", "😂", "🔥", "👀", "✅"]
MAX_MSG_LEN = 4000


def ucolor(uid):
    return PALETTE[int(uid) % len(PALETTE)]


def hp(pw, salt, iters=PBKDF2_ITERS):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), iters).hex()


def th(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@st.cache_resource
def _rl_store():
    return {}


def rate_limited(key, limit=8, window=300):
    d, now = _rl_store(), time.time()
    d[key] = [t for t in d.get(key, []) if now - t < window]
    return len(d[key]) >= limit


def rate_hit(key):
    _rl_store().setdefault(key, []).append(time.time())


def new_group_code():
    while True:
        c = secrets.token_hex(5).upper()
        if not q("SELECT 1 FROM groups WHERE code=?", (c,), one=True):
            return c


def fmt_dt(ts):
    return datetime.fromtimestamp(ts, TR_TZ).strftime("%d.%m %H:%M")


def fmt_hm(ts):
    return datetime.fromtimestamp(ts, TR_TZ).strftime("%H:%M")


def day_label(ts):
    d = datetime.fromtimestamp(ts, TR_TZ).date()
    t = today_tr()
    if d == t:
        return "Bugün"
    if d == t - timedelta(days=1):
        return "Dün"
    return d.strftime("%d.%m.%Y")


def format_chat_text(raw: str, names=None) -> str:
    def _mention(m):
        if names is None or m.group(1).lower() in names:
            return f'<span class="mention">@{m.group(1)}</span>'
        return m.group(0)

    parts = URL_RE.split(raw)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            safe_url = html.escape(part, quote=True)
            out.append(f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_url}</a>')
        else:
            escaped = html.escape(part)
            escaped = MENTION_RE.sub(_mention, escaped)
            out.append(escaped.replace("\n", "<br>"))
    return "".join(out)


def qp_int(key, default=0):
    try:
        return int(st.query_params.get(key, default) or default)
    except (ValueError, TypeError):
        return default


def register(n, p):
    n = n.strip()
    if not NAME_RE.match(n):
        return "Kullanıcı adı 2-24 karakter olmalı; sadece harf, rakam ve _ kullanılabilir."
    if len(p) < 6:
        return "Şifre en az 6 karakter olmalı."
    if rate_limited("reg:global", limit=30, window=600):
        return "Çok fazla kayıt denemesi. Biraz sonra tekrar dene."
    rate_hit("reg:global")
    if q("SELECT 1 FROM users WHERE name=?", (n,), one=True):
        return "Bu kullanıcı adı zaten alınmış."
    s = secrets.token_hex(16)
    try:
        q(
            "INSERT INTO users(name,pw,salt,created,last_seen,iters,theme) VALUES(?,?,?,?,?,?,?)",
            (n, hp(p, s), s, time.time(), time.time(), PBKDF2_ITERS, "aurora"),
            w=True,
        )
    except sqlite3.IntegrityError:
        return "Bu kullanıcı adı zaten alınmış."
    return None


def login(n, p):
    key = "login:" + n.strip().lower()
    if rate_limited(key):
        return "RATE"
    u = q("SELECT * FROM users WHERE name=?", (n.strip(),), one=True)
    iters = (u["iters"] if u and u["iters"] else 200_000) if u else PBKDF2_ITERS
    if not u or not hmac.compare_digest(u["pw"], hp(p, u["salt"], iters)):
        rate_hit(key)
        return None
    _rl_store().pop(key, None)
    if iters < PBKDF2_ITERS:
        q("UPDATE users SET pw=?, iters=? WHERE id=?", (hp(p, u["salt"], PBKDF2_ITERS), PBKDF2_ITERS, u["id"]), w=True)
    t = secrets.token_urlsafe(24)
    q("INSERT INTO sessions VALUES(?,?,?)", (th(t), u["id"], time.time() + SESSION_DAYS * 86400), w=True)
    q("UPDATE users SET last_seen=? WHERE id=?", (time.time(), u["id"]), w=True)
    return u["id"], t


def me_():
    if "uid" not in st.session_state and (t := st.query_params.get("t")):
        s = q("SELECT * FROM sessions WHERE token=? AND expires>?", (th(t), time.time()), one=True)
        if s:
            st.session_state.update(uid=s["uid"], tok=t)
    if "uid" not in st.session_state:
        return None
    u = q("SELECT * FROM users WHERE id=?", (st.session_state["uid"],), one=True)
    if not u:
        st.session_state.pop("uid", None)
    return u


def touch_seen(uid, force=False):
    if not force and time.time() - st.session_state.get("_seen_ts", 0) < 30:
        return
    st.session_state["_seen_ts"] = time.time()
    q("UPDATE users SET last_seen=? WHERE id=?", (time.time(), uid), w=True)


def uname(uid):
    r = q("SELECT name FROM users WHERE id=?", (uid,), one=True)
    return r["name"] if r else "Bilinmeyen"


def invite_link(code):
    try:
        full_url = getattr(st.context, "url", None)
        if full_url:
            p = urlparse(full_url)
            if p.scheme and p.netloc:
                return f"{p.scheme}://{p.netloc}/?davet={code}"
    except Exception:
        pass
    try:
        hdrs = st.context.headers
        host = hdrs.get("Host") or hdrs.get("host") or ""
        if host:
            proto = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
            return f"{proto}://{host}/?davet={code}"
    except Exception:
        pass
    return f"?davet={code}"


def group_usage_bytes(gid):
    r = q("SELECT COALESCE(SUM(size),0) s FROM files WHERE gid=?", (gid,), one=True)
    return r["s"] if r else 0


def upload_error(gid, name, size):
    if Path(name).suffix.lower() in BLOCKED_EXTS:
        return f"'{Path(name).suffix}' uzantılı dosyalar güvenlik nedeniyle yüklenemez."
    if size > MAX_UPLOAD_MB * 1048576:
        return f"Dosya çok büyük (en fazla {MAX_UPLOAD_MB} MB)."
    if group_usage_bytes(gid) + size > GROUP_QUOTA_MB * 1048576:
        return f"Grup depolama kotası doldu ({GROUP_QUOTA_MB} MB)."
    return None


def save_uploaded_file(gid, uid, uf):
    sn = f"{uuid.uuid4().hex}_{Path(uf.name).name}"
    with open(UP / sn, "wb") as o:
        shutil.copyfileobj(uf, o, 1 << 20)
    return q(
        "INSERT INTO files(gid,name,path,size,uid,ts) VALUES(?,?,?,?,?,?)",
        (gid, Path(uf.name).name, sn, uf.size, uid, time.time()),
        w=True,
    )


def save_raw_bytes_file(gid, uid, filename, raw_bytes):
    sn = f"{uuid.uuid4().hex}_{Path(filename).name}"
    (UP / sn).write_bytes(raw_bytes)
    return q(
        "INSERT INTO files(gid,name,path,size,uid,ts) VALUES(?,?,?,?,?,?)",
        (gid, filename, sn, len(raw_bytes), uid, time.time()),
        w=True,
    )


@lru_cache(maxsize=48)
def _data_uri(path_str, mtime, mime):
    b64 = base64.b64encode(Path(path_str).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def media_data_uri(path: Path, ext_map: dict, max_bytes: int):
    ext = path.suffix.lower()
    if ext not in ext_map or not path.exists():
        return None
    s = path.stat()
    if s.st_size > max_bytes:
        return None
    return _data_uri(str(path), s.st_mtime, ext_map[ext])


def ensure_voice_channels(gid):
    vcs = q("SELECT * FROM voice_channels WHERE gid=? ORDER BY id", (gid,))
    if not vcs:
        now = time.time()
        for name, lim in (("Genel Sohbet", 0), ("Oyun Odası", 10), ("Çalışma / Odak", 12)):
            q("INSERT INTO voice_channels(gid,name,user_limit,created) VALUES(?,?,?,?)", (gid, name, lim, now), w=True)
        vcs = q("SELECT * FROM voice_channels WHERE gid=? ORDER BY id", (gid,))
    return vcs


def make_room_hash(group_code: str, vc_id: int) -> str:
    return hashlib.sha256(f"ekip-voice-v6:{group_code}:{vc_id}".encode()).hexdigest()[:12]


def make_peer_id(room_hash: str, uid: int) -> str:
    return f"ekipv6-{room_hash}-u{uid}"


def cleanup_stale_voice():
    q("DELETE FROM voice_presence WHERE last_ping < ?", (time.time() - VOICE_TTL,), w=True)


def vc_join(gid, uid, vc_id, peer_id):
    now = time.time()
    q(
        """INSERT INTO voice_presence(gid,uid,vc_id,peer_id,joined_at,last_ping) VALUES(?,?,?,?,?,?)
           ON CONFLICT(gid,uid) DO UPDATE SET
             vc_id=excluded.vc_id, peer_id=excluded.peer_id, last_ping=excluded.last_ping,
             joined_at=CASE WHEN voice_presence.vc_id=excluded.vc_id
                            THEN voice_presence.joined_at ELSE excluded.joined_at END""",
        (gid, uid, vc_id, peer_id, now, now),
        w=True,
    )


def delete_group(gid):
    for f in q("SELECT path FROM files WHERE gid=?", (gid,)):
        (UP / f["path"]).unlink(missing_ok=True)
    c = conn()
    try:
        c.execute("DELETE FROM message_reactions WHERE mid IN (SELECT id FROM messages WHERE gid=?)", (gid,))
        c.execute("DELETE FROM poll_votes WHERE pid IN (SELECT id FROM polls WHERE gid=?)", (gid,))
        c.execute("DELETE FROM poll_options WHERE pid IN (SELECT id FROM polls WHERE gid=?)", (gid,))
        for tbl in ("voice_presence", "voice_channels", "polls", "files", "notes", "tasks", "messages", "members"):
            c.execute(f"DELETE FROM {tbl} WHERE gid=?", (gid,))
        c.execute("DELETE FROM groups WHERE id=?", (gid,))
        c.commit()
    finally:
        c.close()


def render_guide_content():
    """Hem karşılama merkezinde hem de rehber sayfasında ortak kullanılır."""
    render_html("""
    <div class="step-grid">
      <div class="step-card">
        <div class="step-num">1</div>
        <div class="step-title">Grup Kur veya Davetle Katıl</div>
        <div class="step-text">Kendi çalışma alanını oluşturabilir ya da arkadaşının paylaştığı <strong>davet linki / 10 haneli kod</strong> ile mevcut bir ekibe katılabilirsin.</div>
      </div>
      <div class="step-card">
        <div class="step-num">2</div>
        <div class="step-title">Ekibini Tek Tıkla Davet Et</div>
        <div class="step-text">Sol menüdeki <strong>👥 Üyeler & Davet</strong> sekmesinden davet linkini kopyalayıp WhatsApp veya Discord'dan gönder; tıklayan herkes anında katılır.</div>
      </div>
      <div class="step-card">
        <div class="step-num">3</div>
        <div class="step-title">Sohbet Et, Sese Gir & Planla</div>
        <div class="step-text">Sol menüden <strong>Sohbet</strong>, <strong>Ses Kanalları</strong>, <strong>Görevler</strong> veya <strong>Notlar</strong> bölümlerine geçerek ekibinle eşzamanlı çalışabilirsin.</div>
      </div>
    </div>
    <div class="feat-grid">
      <div class="feat-card">
        <div class="feat-head">💬 Sohbet & Sesli Mesaj</div>
        <div class="feat-body">Art arda gelen mesajları otomatik gruplayan sade akış, <strong>@kullanıcı</strong> etiketleme, mesaj yanıtlama, emoji tepkileri, fotoğraf/dosya ve tarayıcıdan sesli mesaj.</div>
      </div>
      <div class="feat-card">
        <div class="feat-head">🔊 WebRTC Canlı Ses Kanalları</div>
        <div class="feat-body"><strong>Bas-Konuş (varsayılan V tuşu)</strong> veya Açık Mikrofon modu, kişi bazlı ses ayarı ve mikrofonu olmayanlar için <strong>Dinleyici Modu</strong>. Sohbet ederken ses kopmasın diye <em>Ayrı Pencerede Aç</em>'ı kullanabilirsin.</div>
      </div>
      <div class="feat-card">
        <div class="feat-head">📋 Görevler (Kanban Panosu)</div>
        <div class="feat-body"><em>Yapılacak → Sürüyor → Bitti</em> sütunlarıyla ekip işlerini takip et; her göreve öncelik seviyesi, son tarih ve sorumlu kişi ata.</div>
      </div>
      <div class="feat-card">
        <div class="feat-head">📊 Anketler</div>
        <div class="feat-body">Toplantı saati, oyun seçimi veya proje kararları için çok seçenekli anketler başlat, canlı oy dağılımını yüzdelik çubuklarla gör.</div>
      </div>
      <div class="feat-card">
        <div class="feat-head">📝 Ortak Notlar (Markdown)</div>
        <div class="feat-body">Toplantı tutanakları, kod parçacıkları veya kurallar için Markdown destekli ortak notlar oluştur ve önizle.</div>
      </div>
      <div class="feat-card">
        <div class="feat-head">📁 Dosyalar & 🎨 Kişisel Temalar</div>
        <div class="feat-body">Ekip içi ortak dosya deposunu kullan; sol alt paneldeki <strong>🎨 Tema</strong> menüsünden arayüz rengini kendi zevkine göre değiştir.</div>
      </div>
    </div>
    """)


def rr():
    st.rerun()


# =====================================================================
# WEBRTC SES KANALI STÜDYOSU v8.0
# =====================================================================
VOICE_STUDIO_TEMPLATE = r"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>🔊 __TITLE__</title>
<script src="https://unpkg.com/peerjs@1.5.4/dist/peerjs.min.js"></script>
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
* { box-sizing: border-box; margin: 0; padding: 0; }
:root { --accent: __ACCENT__; }
body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  background: radial-gradient(circle at top left, #131c31 0%, #0b0e16 55%, #0f1022 100%);
  color: #f1f5f9; min-height: 100vh; padding: 14px; user-select: none;
}
.studio { max-width: 1120px; margin: 0 auto; display: flex; flex-direction: column; gap: 12px; }
.topbar {
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
  background: rgba(20, 24, 36, 0.92); border: 1px solid rgba(255,255,255,0.09); border-radius: 14px; padding: 12px 16px;
}
.tb-left { display: flex; align-items: center; gap: 12px; }
.vc-badge {
  width: 40px; height: 40px; border-radius: 12px; background: linear-gradient(135deg, var(--accent), #10b981);
  display: flex; align-items: center; justify-content: center; font-size: 1.25rem;
}
.tb-title { font-size: 1.05rem; font-weight: 700; color: #f8fafc; }
.tb-sub { font-size: 0.78rem; color: #94a3b8; margin-top: 2px; display: flex; align-items: center; gap: 8px; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #64748b; display: inline-block; }
.status-dot.connected { background: #22c55e; box-shadow: 0 0 8px #22c55e; }
.status-dot.connecting { background: #f59e0b; box-shadow: 0 0 8px #f59e0b; }
.status-dot.error { background: #ef4444; }
.tb-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }

.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  padding: 8px 13px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.12);
  background: rgba(30, 35, 50, 0.95); color: #f1f5f9; font-size: 0.83rem; font-weight: 600;
  cursor: pointer; transition: all 0.15s ease; font-family: inherit;
}
.btn:hover { background: rgba(48, 55, 78, 0.95); border-color: rgba(255,255,255,0.22); }
.btn:active { transform: scale(0.98); }
.btn-green { background: #16a34a; border-color: #22c55e; color: #fff; }
.btn-green:hover { background: #15803d; }
.btn-danger-solid { background: #dc2626; border-color: #ef4444; color: #fff; }
.btn-danger-solid:hover { background: #b91c1c; }
.btn-accent { background: var(--accent); border-color: var(--accent); color: #fff; }
.btn-accent:hover { filter: brightness(0.92); }
.btn-active { background: rgba(239, 68, 68, 0.24); border-color: #ef4444; color: #fecaca; }
.btn-recording { background: rgba(245, 158, 11, 0.25); border-color: #f59e0b; color: #fde68a; animation: pulseBorder 1s infinite; }
@keyframes pulseBorder { 0%, 100% { box-shadow: 0 0 0 0 rgba(245,158,11,0.45); } 50% { box-shadow: 0 0 0 5px rgba(245,158,11,0); } }

.alert-banner {
  display: none; background: rgba(245, 158, 11, 0.13); border: 1px solid rgba(245, 158, 11, 0.44);
  color: #fde68a; padding: 13px 16px; border-radius: 12px; font-size: 0.84rem; line-height: 1.5;
  flex-direction: column; gap: 10px;
}
.alert-banner.show { display: flex; }
.alert-actions { display: flex; flex-wrap: wrap; gap: 8px; }

.main-grid { display: grid; grid-template-columns: 1.55fr 1fr; gap: 12px; }
@media (max-width: 820px) { .main-grid { grid-template-columns: 1fr; } }

.panel { background: rgba(18, 22, 33, 0.90); border: 1px solid rgba(255,255,255,0.08); border-radius: 14px; padding: 14px; }
.panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.panel-title { font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #94a3b8; }

.peers-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(195px, 1fr)); gap: 10px; min-height: 220px; align-content: start; }
.peer-card {
  background: rgba(27, 32, 47, 0.92); border: 2px solid rgba(255,255,255,0.07); border-radius: 14px;
  padding: 14px 12px 12px; display: flex; flex-direction: column; align-items: center; gap: 8px;
  transition: border-color 0.14s, box-shadow 0.14s;
}
.peer-card.speaking { border-color: #22c55e; box-shadow: 0 0 20px rgba(34, 197, 94, 0.28); }
.peer-avatar {
  width: 58px; height: 58px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  font-size: 1.4rem; font-weight: 800; color: #090c12; border: 3px solid transparent; transition: box-shadow 0.12s, border-color 0.12s;
}
.peer-card.speaking .peer-avatar { border-color: #22c55e; box-shadow: 0 0 0 4px rgba(34, 197, 94, 0.28); }
.peer-name { font-size: 0.9rem; font-weight: 700; color: #f8fafc; text-align: center; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.peer-tags { display: flex; gap: 5px; flex-wrap: wrap; justify-content: center; }
.ptag { font-size: 0.69rem; font-weight: 600; padding: 2px 7px; border-radius: 999px; background: rgba(255,255,255,0.07); color: #cbd5e1; }
.ptag.live { background: rgba(34,197,94,0.2); color: #86efac; }
.ptag.muted { background: rgba(239,68,68,0.2); color: #fca5a5; }
.ptag.ptt { background: rgba(88,101,242,0.22); color: #c7d2fe; }
.ptag.listen { background: rgba(56,189,248,0.2); color: #7dd3fc; }

.peer-vol { width: 100%; margin-top: 4px; display: flex; align-items: center; gap: 6px; font-size: 0.72rem; color: #94a3b8; }
.peer-vol input[type="range"] { flex: 1; accent-color: var(--accent); cursor: pointer; }
.peer-mute-mini { background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.1); color: #e2e8f0; border-radius: 6px; padding: 2px 6px; font-size: 0.72rem; cursor: pointer; }
.peer-mute-mini.off { background: rgba(239,68,68,0.25); border-color: #ef4444; }

.ptt-zone { margin-top: 12px; display: flex; flex-direction: column; gap: 10px; }
.ptt-big-btn {
  width: 100%; padding: 18px 16px; border-radius: 14px; border: 2px dashed rgba(255, 255, 255, 0.25);
  background: rgba(255, 255, 255, 0.05); color: #e0e7ff; font-size: 0.98rem; font-weight: 700; cursor: pointer;
  display: flex; flex-direction: column; align-items: center; gap: 4px; transition: all 0.12s ease; touch-action: none;
}
.ptt-big-btn:hover { background: rgba(255, 255, 255, 0.10); border-color: var(--accent); }
.ptt-big-btn.transmitting {
  background: linear-gradient(135deg, #16a34a, #0d9488); border: 2px solid #4ade80; color: #ffffff;
  box-shadow: 0 0 28px rgba(34, 197, 94, 0.38); transform: scale(0.99);
}
.ptt-hint { font-size: 0.76rem; opacity: 0.8; font-weight: 500; }

.dock {
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between;
  background: rgba(13, 16, 24, 0.95); border: 1px solid rgba(255,255,255,0.09); border-radius: 14px; padding: 10px 14px;
}
.dock-group { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }

.ctrl-row { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }
.ctrl-label { display: flex; justify-content: space-between; align-items: center; font-size: 0.78rem; color: #cbd5e1; font-weight: 600; }
select {
  width: 100%; padding: 8px 10px; border-radius: 9px; background: rgba(11, 14, 22, 0.95); color: #f1f5f9;
  border: 1px solid rgba(255,255,255,0.14); font-family: inherit; font-size: 0.82rem;
}
input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }

.mode-switch { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.mode-btn {
  padding: 8px; border-radius: 9px; border: 1px solid rgba(255,255,255,0.12); background: rgba(15, 19, 30, 0.9);
  color: #94a3b8; font-size: 0.8rem; font-weight: 600; cursor: pointer; font-family: inherit; transition: 0.15s;
}
.mode-btn.active { background: var(--accent); border-color: var(--accent); color: #fff; }

.keybind-box {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  background: rgba(11, 14, 22, 0.9); border: 1px solid rgba(255,255,255,0.12); border-radius: 10px; padding: 8px 10px;
}
.kbd {
  background: #1e293b; border: 1px solid #475569; border-bottom-width: 3px; color: #f8fafc;
  padding: 4px 12px; border-radius: 7px; font-size: 0.85rem; font-weight: 700; font-family: monospace;
}

.meter-wrap { position: relative; height: 16px; background: rgba(10, 12, 18, 0.95); border: 1px solid rgba(255,255,255,0.12); border-radius: 999px; overflow: hidden; }
.meter-fill { height: 100%; width: 0%; background: linear-gradient(90deg, #22c55e 0%, #eab308 72%, #ef4444 100%); transition: width 0.05s linear; }
.meter-thresh { position: absolute; top: 0; bottom: 0; width: 2px; background: #f8fafc; box-shadow: 0 0 6px #fff; left: 18%; pointer-events: none; }

.toggle-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.chk {
  display: flex; align-items: center; gap: 7px; background: rgba(13, 16, 24, 0.85); border: 1px solid rgba(255,255,255,0.08);
  padding: 7px 9px; border-radius: 9px; font-size: 0.77rem; color: #cbd5e1; cursor: pointer;
}
.chk input { accent-color: var(--accent); cursor: pointer; }

.log-box {
  margin-top: 8px; font-size: 0.73rem; color: #94a3b8; background: rgba(10, 12, 18, 0.85);
  border: 1px solid rgba(255,255,255,0.06); border-radius: 9px; padding: 8px 10px; max-height: 82px; overflow-y: auto; line-height: 1.45;
}
</style>
</head>
<body>
<div class="studio">
  <div class="topbar">
    <div class="tb-left">
      <div class="vc-badge">🔊</div>
      <div>
        <div class="tb-title" id="vcTitle"></div>
        <div class="tb-sub">
          <span class="status-dot" id="statusDot"></span>
          <span id="statusText">Bağlanmaya hazır</span>
          <span id="timerText" style="color:#64748b;"></span>
        </div>
      </div>
    </div>
    <div class="tb-actions">
      <button class="btn btn-green" id="btnConnect">🎙️ Sese Bağlan</button>
      <button class="btn" id="btnConnectListen" title="Mikrofon olmadan sadece dinlemek için bağlan">🎧 Dinleyici Gir</button>
      <button class="btn btn-danger-solid" id="btnDisconnect" style="display:none;">📞 Ayrıl</button>
      <button class="btn" id="btnSyncPeers" style="display:none;" title="Odadaki aktif kişileri yeniden tara">🔄 Yenile</button>
      <button class="btn btn-accent" id="btnPopout" title="Ayrı pencerede aç (sekmeler arasında gezerken ses kopmaz)">↗️ Ayrı Pencerede Aç</button>
    </div>
  </div>

  <div class="alert-banner" id="alertBanner">
    <div id="alertMsg"></div>
    <div class="alert-actions">
      <button class="btn btn-accent" id="btnAlertPopout">🚀 Tam Yetkili Ses Penceresini Aç</button>
      <button class="btn btn-green" id="btnAlertListen">🎧 Mikrofonsuz (Dinleyici) Bağlan</button>
      <button class="btn" id="btnAlertRetry">🔄 Mikrofonu Tekrar Dene</button>
    </div>
  </div>

  <div class="main-grid">
    <div class="panel">
      <div class="panel-head">
        <span class="panel-title" id="peerCountTitle">Odadaki Katılımcılar (0)</span>
        <span style="font-size:0.75rem; color:#64748b;">WebRTC P2P HD Ses</span>
      </div>
      <div class="peers-grid" id="peersGrid"></div>
      <div class="ptt-zone" id="pttZone">
        <button class="ptt-big-btn" id="btnPttHold">
          <span id="pttMainLabel">🎙️ BASILI TUT VE KONUŞ</span>
          <span class="ptt-hint" id="pttSubLabel">Klavye kısayolu: [V] — Veya bu alana basılı tut</span>
        </button>
      </div>
    </div>

    <div class="panel">
      <div class="panel-head"><span class="panel-title">🎛️ Ses & Bas-Konuş Ayarları</span></div>

      <div class="ctrl-row">
        <div class="ctrl-label"><span>Konuşma Modu</span></div>
        <div class="mode-switch">
          <button class="mode-btn active" id="modePtt">🎙️ Bas-Konuş (PTT)</button>
          <button class="mode-btn" id="modeVad">🌊 Açık Mikrofon</button>
        </div>
      </div>

      <div class="ctrl-row" id="pttSettingsBox">
        <div class="ctrl-label"><span>Bas-Konuş Tuşu</span></div>
        <div class="keybind-box">
          <span class="kbd" id="keyDisplay">V</span>
          <button class="btn" id="btnRecordKey">⌨️ Tuş Ata</button>
        </div>
        <div class="ctrl-label" style="margin-top:6px;"><span>Bırakma Gecikmesi</span><span id="delayVal">200 ms</span></div>
        <input type="range" id="rangeDelay" min="0" max="600" step="50" value="200" />
        <div style="font-size:0.72rem; color:#64748b; line-height:1.4;">Not: Tarayıcı, pencere odakta değilken tuşu yakalayamaz. Oyun oynarken "Açık Mikrofon" modunu kullan.</div>
      </div>

      <div class="ctrl-row" id="vadSettingsBox" style="display:none;">
        <div class="ctrl-label"><span>Ses Algılama Eşiği (Gürültü Kapısı)</span><span id="vadVal">18%</span></div>
        <input type="range" id="rangeVad" min="2" max="75" step="1" value="18" />
      </div>

      <div class="ctrl-row">
        <div class="ctrl-label"><span>Canlı Mikrofon Seviyesi</span><span id="dbText">Sessiz</span></div>
        <div class="meter-wrap">
          <div class="meter-fill" id="meterFill"></div>
          <div class="meter-thresh" id="meterThresh" style="display:none;"></div>
        </div>
      </div>

      <div class="ctrl-row">
        <div class="ctrl-label"><span>Mikrofon Kazancı</span><span id="gainVal">100%</span></div>
        <input type="range" id="rangeGain" min="0" max="200" step="5" value="100" />
      </div>

      <div class="ctrl-row">
        <div class="ctrl-label"><span>Mikrofon Cihazı</span></div>
        <select id="micSelect"><option value="">Varsayılan Mikrofon</option></select>
      </div>

      <div class="ctrl-row">
        <div class="ctrl-label"><span>Ses İşleme Filtreleri</span></div>
        <div class="toggle-grid">
          <label class="chk"><input type="checkbox" id="chkEcho" checked /> Yankı Engelleme</label>
          <label class="chk"><input type="checkbox" id="chkNoise" checked /> Gürültü Bastırma</label>
          <label class="chk"><input type="checkbox" id="chkAgc" checked /> Oto Kazanç</label>
          <label class="chk"><input type="checkbox" id="chkSfx" checked /> Telsiz Efektleri</label>
        </div>
      </div>

      <div class="log-box" id="logBox">Ses stüdyosu hazır. Bağlanmak için "Sese Bağlan" butonuna bas.</div>
    </div>
  </div>

  <div class="dock">
    <div class="dock-group">
      <button class="btn" id="btnMute">🎤 Mikrofon Açık</button>
      <button class="btn" id="btnDeafen">🎧 Kulaklık Açık</button>
      <button class="btn" id="btnLoopback">🔊 Sesimi Test Et</button>
      <button class="btn btn-green" id="btnEnableMic" style="display:none;">🎙️ Mikrofonu Etkinleştir</button>
    </div>
    <div class="dock-group" style="font-size:0.77rem; color:#94a3b8;">
      <span>💡 Klavye kısayolu için bu pencere odakta olmalı.</span>
    </div>
  </div>
</div>

<script>
const CLEAN_HTML = '<!DOCTYPE html>\n' + document.documentElement.outerHTML;
const CFG = __CFG_JSON__;

const ALLOWED = new Set(CFG.allMemberPeers.map(x => x.peerId));
const SAFE_COLOR = /^#[0-9a-fA-F]{6}$/;
const SAFE_MY_COLOR = SAFE_COLOR.test(CFG.myColor) ? CFG.myColor : '#38bdf8';

let peer = null;
let audioCtx = null;
let rawStream = null;
let micSourceNode = null;
let inputGainNode = null;
let txGainNode = null;
let localAnalyser = null;
let processedDest = null;
let loopbackGain = null;
let keepaliveOsc = null;

let isConnected = false;
let isListenOnly = false;
let isMuted = false;
let isDeafened = false;
let isLoopback = false;
let talkMode = localStorage.getItem('ekip_talk_mode') || 'ptt';
let pttKey = JSON.parse(localStorage.getItem('ekip_ptt_key') || '{"code":"KeyV","label":"V"}');
let pttDelay = parseInt(localStorage.getItem('ekip_ptt_delay') || '200', 10);
let vadThreshold = parseInt(localStorage.getItem('ekip_vad_thresh') || '18', 10);
let micGainPct = parseInt(localStorage.getItem('ekip_mic_gain') || '100', 10);

let recordingKey = false;
let pttHeld = false;
let pttTailTimer = null;
let pttTailActive = false;
let vadHangUntil = 0;
let mySpeaking = false;
let lastBroadcastSpeak = false;
let connectStart = 0;
let timerInterval = null;
let heartbeatInterval = null;
let tickTimer = null;
let tickBuf = null;
let hbCount = 0;
let idRetry = 0;

const remotePeers = new Map();

const $ = (id) => document.getElementById(id);
const peersGrid = $('peersGrid');
const statusDot = $('statusDot');
const statusText = $('statusText');
const timerText = $('timerText');
const logBox = $('logBox');

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}

function addLog(msg) {
  const t = new Date().toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const line = document.createElement('div');
  line.textContent = `[${t}] ${msg}`;
  logBox.prepend(line);
  while (logBox.children.length > 24) logBox.removeChild(logBox.lastChild);
}

function setStatus(state, text) {
  statusDot.className = 'status-dot ' + state;
  statusText.textContent = text;
}

function showAlert(htmlMsg, showPopoutBtn) {
  $('alertMsg').innerHTML = htmlMsg;
  $('btnAlertPopout').style.display = showPopoutBtn ? 'inline-flex' : 'none';
  $('alertBanner').classList.add('show');
}
function hideAlert() { $('alertBanner').classList.remove('show'); }

function playTone(type) {
  if (!$('chkSfx').checked) return;
  try {
    const ctx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.connect(g);
    g.connect(ctx.destination);
    if (type === 'join') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.setValueAtTime(740, now + 0.08);
      g.gain.setValueAtTime(0.08, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
      osc.start(now); osc.stop(now + 0.22);
    } else if (type === 'leave') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(640, now);
      osc.frequency.setValueAtTime(420, now + 0.08);
      g.gain.setValueAtTime(0.08, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
      osc.start(now); osc.stop(now + 0.22);
    } else if (type === 'ptt_on') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(880, now);
      g.gain.setValueAtTime(0.045, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.055);
      osc.start(now); osc.stop(now + 0.06);
    } else if (type === 'ptt_off') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(540, now);
      g.gain.setValueAtTime(0.035, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
      osc.start(now); osc.stop(now + 0.055);
    } else if (type === 'mute') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(360, now);
      g.gain.setValueAtTime(0.05, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.09);
      osc.start(now); osc.stop(now + 0.1);
    }
  } catch (e) {}
}

function formatKeyLabel(e) {
  const map = {
    Space: 'SPACE (Boşluk)',
    ControlLeft: 'Sol CTRL', ControlRight: 'Sağ CTRL',
    AltLeft: 'Sol ALT', AltRight: 'Sağ ALT',
    ShiftLeft: 'Sol SHIFT', ShiftRight: 'Sağ SHIFT',
    CapsLock: 'CAPS LOCK', Tab: 'TAB', Backquote: '` (Backquote)',
    Backslash: '\\', Enter: 'ENTER'
  };
  if (map[e.code]) return map[e.code];
  if (e.code.startsWith('Key')) return e.code.slice(3);
  if (e.code.startsWith('Digit')) return e.code.slice(5);
  return e.code;
}

function syncModeUI() {
  const isPtt = talkMode === 'ptt';
  $('modePtt').classList.toggle('active', isPtt);
  $('modeVad').classList.toggle('active', !isPtt);
  $('pttSettingsBox').style.display = isPtt ? 'flex' : 'none';
  $('vadSettingsBox').style.display = isPtt ? 'none' : 'flex';
  $('pttZone').style.display = (isPtt && !isListenOnly) ? 'flex' : 'none';
  $('meterThresh').style.display = isPtt ? 'none' : 'block';
  $('meterThresh').style.left = vadThreshold + '%';
  $('keyDisplay').textContent = pttKey.label;
  $('pttSubLabel').textContent = `Klavye kısayolu: [${pttKey.label}] — Veya bu alana basılı tut`;
  $('delayVal').textContent = pttDelay + ' ms';
  $('rangeDelay').value = pttDelay;
  $('vadVal').textContent = vadThreshold + '%';
  $('rangeVad').value = vadThreshold;
  $('gainVal').textContent = micGainPct + '%';
  $('rangeGain').value = micGainPct;
  localStorage.setItem('ekip_talk_mode', talkMode);
  broadcastState();
  renderPeers(true);
}

function renderPeers(force) {
  const ae = document.activeElement;
  if (!force && ae && ae.type === 'range' && ae.closest && ae.closest('.peer-card')) return;

  peersGrid.innerHTML = '';
  let count = 0;

  if (isConnected) {
    count++;
    const card = document.createElement('div');
    card.className = 'peer-card' + (mySpeaking ? ' speaking' : '');
    card.id = 'card-self';
    const tags = [];
    if (isDeafened) tags.push('<span class="ptag muted">🔇 Sağır</span>');
    else if (isListenOnly) tags.push('<span class="ptag listen">🎧 Dinleyici</span>');
    else if (isMuted) tags.push('<span class="ptag muted">🔇 Susturuldu</span>');
    else if (mySpeaking) tags.push('<span class="ptag live">🎙️ Konuşuyor</span>');
    else tags.push(`<span class="ptag ptt">${talkMode === 'ptt' ? 'PTT: ' + escapeHtml(pttKey.label) : 'Açık Mic'}</span>`);

    card.innerHTML = `
      <div class="peer-avatar" style="background:${SAFE_MY_COLOR}">${escapeHtml(CFG.myName.charAt(0).toUpperCase())}</div>
      <div class="peer-name">${escapeHtml(CFG.myName)} (Sen)</div>
      <div class="peer-tags">${tags.join('')}</div>
    `;
    peersGrid.appendChild(card);
  }

  remotePeers.forEach((p, pid) => {
    if (!p.connected || pid === CFG.myPeerId) return;
    count++;
    const card = document.createElement('div');
    card.className = 'peer-card' + (p.speaking && !p.localMute && !isDeafened && !p.listenOnly ? ' speaking' : '');
    card.id = 'card-' + pid;

    const tags = [];
    if (p.deafened) tags.push('<span class="ptag muted">🔇 Sağır</span>');
    else if (p.listenOnly) tags.push('<span class="ptag listen">🎧 Dinleyici</span>');
    else if (p.muted) tags.push('<span class="ptag muted">🔇 Susturuldu</span>');
    else if (p.speaking) tags.push('<span class="ptag live">🎙️ Konuşuyor</span>');
    else tags.push('<span class="ptag">Bağlı</span>');

    const initChar = (p.name || '?').charAt(0).toUpperCase();
    const col = SAFE_COLOR.test(p.color) ? p.color : '#38bdf8';
    card.innerHTML = `
      <div class="peer-avatar" style="background:${col}">${escapeHtml(initChar)}</div>
      <div class="peer-name">${escapeHtml(p.name || 'Üye')}</div>
      <div class="peer-tags">${tags.join('')}</div>
      <div class="peer-vol">
        <button class="peer-mute-mini ${p.localMute ? 'off' : ''}" title="Bu kişiyi kendin için sustur">${p.localMute ? '🔇' : '🔊'}</button>
        <input type="range" min="0" max="200" step="5" value="${Number(p.vol) || 100}" />
        <span style="min-width:30px;text-align:right;">${Number(p.vol) || 100}%</span>
      </div>
    `;

    const muteBtn = card.querySelector('.peer-mute-mini');
    const volSlider = card.querySelector('input[type="range"]');
    const volSpan = card.querySelector('.peer-vol span');
    muteBtn.addEventListener('click', () => {
      p.localMute = !p.localMute;
      applyRemoteGain(p);
      renderPeers(true);
    });
    volSlider.addEventListener('input', (ev) => {
      p.vol = parseInt(ev.target.value, 10);
      volSpan.textContent = p.vol + '%';
      applyRemoteGain(p);
    });
    peersGrid.appendChild(card);
  });

  if (count === 0) {
    peersGrid.innerHTML = '<div style="grid-column:1/-1; text-align:center; padding:60px 10px; color:#64748b; font-size:0.88rem;">Henüz sese bağlı değilsin. Yukarıdan <strong>"🎙️ Sese Bağlan"</strong> (veya mikrofonsuz <strong>"🎧 Dinleyici Gir"</strong>) butonuna bas.</div>';
  }
  $('peerCountTitle').textContent = `Odadaki Katılımcılar (${count})`;
}

function applyRemoteGain(p) {
  if (!p.gainNode || !audioCtx) return;
  const g = (isDeafened || p.localMute) ? 0 : (p.vol / 100);
  p.gainNode.gain.setTargetAtTime(g, audioCtx.currentTime, 0.02);
}

function applyAllRemoteGains() { remotePeers.forEach(p => applyRemoteGain(p)); }

function makeStatePayload(kind) {
  return {
    type: kind || 'state',
    speaking: mySpeaking,
    muted: isMuted,
    deafened: isDeafened,
    listenOnly: isListenOnly,
    mode: talkMode
  };
}

function broadcastState(kind) {
  const payload = makeStatePayload(kind);
  remotePeers.forEach(p => {
    if (p.conn && p.conn.open) {
      try { p.conn.send(payload); } catch (e) {}
    }
  });
}

async function refreshMicList() {
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    const devs = await navigator.mediaDevices.enumerateDevices();
    const mics = devs.filter(d => d.kind === 'audioinput');
    const sel = $('micSelect');
    const cur = sel.value;
    sel.innerHTML = '<option value="">Varsayılan Mikrofon</option>';
    mics.forEach((m, i) => {
      const opt = document.createElement('option');
      opt.value = m.deviceId;
      opt.textContent = m.label || `Mikrofon ${i + 1}`;
      sel.appendChild(opt);
    });
    if (cur) sel.value = cur;
  } catch (e) {}
}

function initAudioGraphBase() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
  if (!processedDest) {
    processedDest = audioCtx.createMediaStreamDestination();
    keepaliveOsc = audioCtx.createOscillator();
    const silentGain = audioCtx.createGain();
    silentGain.gain.value = 0;
    keepaliveOsc.connect(silentGain);
    silentGain.connect(processedDest);
    keepaliveOsc.start();
  }
  if (!inputGainNode) {
    inputGainNode = audioCtx.createGain();
    inputGainNode.gain.value = micGainPct / 100;
    localAnalyser = audioCtx.createAnalyser();
    localAnalyser.fftSize = 512;
    txGainNode = audioCtx.createGain();
    txGainNode.gain.value = 0;
    loopbackGain = audioCtx.createGain();
    loopbackGain.gain.value = isLoopback ? 0.85 : 0;

    inputGainNode.connect(localAnalyser);
    inputGainNode.connect(txGainNode);
    txGainNode.connect(processedDest);
    txGainNode.connect(loopbackGain);
    loopbackGain.connect(audioCtx.destination);
  }
}

async function attachMicrophone() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    const e = new Error('Tarayıcı mikrofon API desteklemiyor veya HTTPS bağlantısı yok.');
    e.name = 'NoMediaApi';
    throw e;
  }
  const devId = $('micSelect').value;
  const preferred = {
    audio: {
      deviceId: devId ? { exact: devId } : undefined,
      echoCancellation: $('chkEcho').checked,
      noiseSuppression: $('chkNoise').checked,
      autoGainControl: $('chkAgc').checked,
    },
    video: false
  };

  let stream = null;
  try {
    stream = await navigator.mediaDevices.getUserMedia(preferred);
  } catch (firstErr) {
    if (firstErr.name === 'OverconstrainedError' || firstErr.name === 'ConstraintNotSatisfiedError' || devId) {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    } else {
      throw firstErr;
    }
  }

  if (rawStream) rawStream.getTracks().forEach(t => t.stop());
  if (micSourceNode) { try { micSourceNode.disconnect(); } catch (e) {} }

  rawStream = stream;
  await refreshMicList();
  initAudioGraphBase();
  if (audioCtx.state === 'suspended') await audioCtx.resume();
  micSourceNode = audioCtx.createMediaStreamSource(rawStream);
  micSourceNode.connect(inputGainNode);
  isListenOnly = false;
  $('btnEnableMic').style.display = 'none';
}

function explainMicError(err) {
  const inIframe = (window.self !== window.top);
  const name = (err && err.name) || '';
  if (inIframe && (name === 'NotAllowedError' || name === 'SecurityError' || name === 'PermissionDeniedError')) {
    return {
      html: '<strong>Mikrofon gömülü pencere içinde engellendi.</strong> Sağdaki <em>"🚀 Tam Yetkili Ses Penceresini Aç"</em> butonuna basarak sorunsuz bağlanabilir, ya da hemen <em>"🎧 Mikrofonsuz Bağlan"</em> ile dinlemeye geçebilirsin.',
      showPop: true
    };
  }
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return {
      html: '<strong>Tarayıcı mikrofon iznini reddetti.</strong> Adres çubuğunun solundaki <strong>kilit / ayar simgesine</strong> tıkla → <strong>Mikrofon → İzin Ver</strong> yapıp <em>"Mikrofonu Tekrar Dene"</em> butonuna bas. (İstersen şimdi <strong>Dinleyici Modu</strong> ile katılabilirsin.)',
      showPop: inIframe
    };
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return {
      html: '<strong>Takılı mikrofon bulunamadı.</strong> Kulaklık/mikrofon kablosunu kontrol et veya <strong>Dinleyici Modu</strong> ile girip arkadaşlarını dinle.',
      showPop: false
    };
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return {
      html: '<strong>Mikrofon başka bir uygulama tarafından kullanılıyor</strong> veya Windows <em>Ayarlar → Gizlilik → Mikrofon</em> izni kapalı. Diğer uygulamayı kapatıp tekrar dene ya da <strong>Dinleyici Modu</strong> ile katıl.',
      showPop: false
    };
  }
  return {
    html: `<strong>Mikrofon başlatılamadı (${escapeHtml(name || 'Hata')}).</strong> İstersen <strong>Ayrı Pencerede Aç</strong> veya <strong>Dinleyici Modu</strong> ile bağlanabilirsin.`,
    showPop: inIframe
  };
}

function tick() {
  if (!isConnected || !localAnalyser) return;

  let level = 0;
  if (!isListenOnly && rawStream) {
    if (!tickBuf || tickBuf.length !== localAnalyser.fftSize) tickBuf = new Uint8Array(localAnalyser.fftSize);
    localAnalyser.getByteTimeDomainData(tickBuf);
    let sum = 0;
    for (let i = 0; i < tickBuf.length; i++) {
      const v = (tickBuf[i] - 128) / 128;
      sum += v * v;
    }
    level = Math.min(100, Math.round(Math.sqrt(sum / tickBuf.length) * 280));
  }
  $('meterFill').style.width = level + '%';
  $('dbText').textContent = isListenOnly ? 'Dinleyici' : (level > 3 ? (level + '%') : 'Sessiz');

  let wantTx = false;
  if (!isListenOnly && !isMuted && !isDeafened) {
    if (talkMode === 'ptt') {
      wantTx = pttHeld || pttTailActive;
    } else {
      const now = performance.now();
      if (level >= vadThreshold) vadHangUntil = now + 350;
      wantTx = now < vadHangUntil;
    }
  }

  if (txGainNode && audioCtx) {
    txGainNode.gain.setTargetAtTime(wantTx ? 1.0 : 0.0, audioCtx.currentTime, 0.015);
  }

  const nowSpeaking = wantTx && (talkMode === 'ptt' ? true : level >= Math.max(3, vadThreshold - 5));
  if (nowSpeaking !== mySpeaking) {
    mySpeaking = nowSpeaking;
    const selfCard = $('card-self');
    if (selfCard) selfCard.classList.toggle('speaking', mySpeaking);
    $('btnPttHold').classList.toggle('transmitting', talkMode === 'ptt' && wantTx);
    if (mySpeaking !== lastBroadcastSpeak) {
      lastBroadcastSpeak = mySpeaking;
      broadcastState('state');
    }
  }

  remotePeers.forEach((p, pid) => {
    if (p.connected && p.analyser && !p.localMute && !isDeafened) {
      if (!p.rbuf || p.rbuf.length !== p.analyser.fftSize) p.rbuf = new Uint8Array(p.analyser.fftSize);
      p.analyser.getByteTimeDomainData(p.rbuf);
      let rs = 0;
      for (let j = 0; j < p.rbuf.length; j++) {
        const rv = (p.rbuf[j] - 128) / 128;
        rs += rv * rv;
      }
      const rlvl = Math.sqrt(rs / p.rbuf.length) * 280;
      const card = $('card-' + pid);
      if (card) card.classList.toggle('speaking', (p.speaking || rlvl > 6) && !p.muted && !p.deafened && !p.listenOnly);
    }
  });
}

function startAudioLoop() {
  if (tickTimer) clearInterval(tickTimer);
  tickTimer = setInterval(tick, 50);
}

function ensureRemoteEntry(pid) {
  if (!ALLOWED.has(pid)) return null;
  const known = CFG.allMemberPeers.find(x => x.peerId === pid);
  if (!known) return null;
  if (!remotePeers.has(pid)) {
    remotePeers.set(pid, {
      uid: known.uid,
      name: String(known.name || 'Üye'),
      color: SAFE_COLOR.test(known.color) ? known.color : '#38bdf8',
      connected: false,
      announced: false,
      lastSeen: Date.now(),
      lastTry: 0,
      call: null, conn: null, audioEl: null, gainNode: null, analyser: null, rbuf: null,
      vol: 100, localMute: false, speaking: false, muted: false, deafened: false, listenOnly: false, mode: 'ptt'
    });
  }
  return remotePeers.get(pid);
}

function attachRemoteStream(pid, stream) {
  const p = ensureRemoteEntry(pid);
  if (!p) return;
  p.connected = true;
  p.lastSeen = Date.now();

  if (p.audioEl) {
    try { p.audioEl.pause(); p.audioEl.srcObject = null; } catch (e) {}
  }
  const el = document.createElement('audio');
  el.srcObject = stream;
  el.autoplay = true;
  el.playsInline = true;
  el.muted = true;
  el.play().catch(() => {});
  p.audioEl = el;

  try {
    const src = audioCtx.createMediaStreamSource(stream);
    const gain = audioCtx.createGain();
    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 256;
    src.connect(analyser);
    analyser.connect(gain);
    gain.connect(audioCtx.destination);
    p.gainNode = gain;
    p.analyser = analyser;
    applyRemoteGain(p);
  } catch (e) {
    el.muted = isDeafened || p.localMute;
  }

  if (!p.announced) {
    p.announced = true;
    addLog(`${p.name} ile ses bağlantısı kuruldu.`);
    playTone('join');
  }
  renderPeers();
}

function setupDataConn(c) {
  const pid = c.peer;
  if (pid === CFG.myPeerId) return;
  const p = ensureRemoteEntry(pid);
  if (!p) { try { c.close(); } catch (e) {} return; }
  if (p.conn && p.conn !== c) {
    try { p.conn.close(); } catch (e) {}
  }
  p.conn = c;

  c.on('open', () => {
    p.connected = true;
    p.lastSeen = Date.now();
    try { c.send(makeStatePayload('state')); } catch (e) {}
    renderPeers();
  });

  c.on('data', (msg) => {
    if (!msg || typeof msg !== 'object') return;
    if (msg.type === 'bye') {
      removePeer(pid);
      return;
    }
    if (msg.type === 'state' || msg.type === 'ping') {
      const entry = ensureRemoteEntry(pid);
      if (!entry) return;
      entry.connected = true;
      entry.lastSeen = Date.now();
      entry.speaking = !!msg.speaking;
      entry.muted = !!msg.muted;
      entry.deafened = !!msg.deafened;
      entry.listenOnly = !!msg.listenOnly;
      entry.mode = (msg.mode === 'vad') ? 'vad' : 'ptt';
      renderPeers();
    }
  });

  c.on('close', () => {
    const cur = remotePeers.get(pid);
    if (cur && cur.conn === c) {
      cur.conn = null;
      if (!cur.call || !cur.call.open) removePeer(pid);
    }
  });
}

function setupMediaCall(call) {
  const pid = call.peer;
  if (pid === CFG.myPeerId) return;
  const p = ensureRemoteEntry(pid);
  if (!p) { try { call.close(); } catch (e) {} return; }
  if (p.call && p.call !== call) {
    try { p.call.close(); } catch (e) {}
  }
  p.call = call;

  call.on('stream', (remoteStream) => attachRemoteStream(pid, remoteStream));

  call.on('close', () => {
    const cur = remotePeers.get(pid);
    if (cur && cur.call === call) {
      cur.call = null;
      if (!cur.conn || !cur.conn.open) removePeer(pid);
    }
  });

  call.on('error', () => {
    const cur = remotePeers.get(pid);
    if (cur && cur.call === call) {
      cur.call = null;
      if (!cur.connected) remotePeers.delete(pid);
    }
  });
}

function removePeer(pid) {
  const p = remotePeers.get(pid);
  if (!p) return;
  const wasConnected = p.connected;
  const oldName = p.name;
  try { if (p.audioEl) { p.audioEl.pause(); p.audioEl.srcObject = null; } } catch (e) {}
  try { if (p.call) p.call.close(); } catch (e) {}
  try { if (p.conn) p.conn.close(); } catch (e) {}
  remotePeers.delete(pid);
  if (wasConnected) {
    addLog(`${oldName} kanaldan ayrıldı.`);
    playTone('leave');
    renderPeers();
  }
}

function callTargetPeer(target) {
  if (!peer || !isConnected || target.peerId === CFG.myPeerId) return;
  if (CFG.myPeerId > target.peerId) return;
  const existing = remotePeers.get(target.peerId);
  if (existing && existing.connected && existing.call) return;
  if (existing && Date.now() - (existing.lastTry || 0) < 10000) return;

  const entry = ensureRemoteEntry(target.peerId);
  if (!entry) return;
  entry.lastTry = Date.now();
  try {
    const call = peer.call(target.peerId, processedDest.stream);
    if (call) setupMediaCall(call);
    const dc = peer.connect(target.peerId);
    if (dc) setupDataConn(dc);
  } catch (e) {}
}

function discoverPeers() {
  CFG.allMemberPeers
    .filter(x => x.peerId !== CFG.myPeerId)
    .forEach(t => callTargetPeer(t));
}

async function connectVoice(listenOnlyMode) {
  if (isConnected) return;
  hideAlert();
  if (typeof Peer === 'undefined') {
    setStatus('error', 'WebRTC kütüphanesi yüklenemedi');
    addLog('PeerJS yüklenemedi. İnternet bağlantını kontrol et.');
    return;
  }

  initAudioGraphBase();
  if (audioCtx.state === 'suspended') {
    try { await audioCtx.resume(); } catch (e) {}
  }

  if (listenOnlyMode) {
    isListenOnly = true;
    $('btnEnableMic').style.display = 'inline-flex';
    addLog('Dinleyici modunda (mikrofonsuz) bağlanılıyor…');
  } else {
    setStatus('connecting', 'Mikrofon başlatılıyor…');
    try {
      await attachMicrophone();
    } catch (err) {
      setStatus('error', 'Mikrofon izni alınamadı');
      addLog('Mikrofon erişimi başarısız: ' + (err.name || err.message));
      const info = explainMicError(err);
      showAlert(info.html, info.showPop);
      return;
    }
  }

  setStatus('connecting', 'Ses sunucusuna bağlanılıyor…');
  peer = new Peer(CFG.myPeerId, { debug: 0, config: { iceServers: CFG.iceServers } });

  peer.on('open', () => {
    idRetry = 0;
    isConnected = true;
    connectStart = Date.now();
    $('btnConnect').style.display = 'none';
    $('btnConnectListen').style.display = 'none';
    $('btnDisconnect').style.display = 'inline-flex';
    $('btnSyncPeers').style.display = 'inline-flex';
    setStatus('connected', isListenOnly ? 'Bağlı · Dinleyici Modu' : 'Bağlı · HD Ses');
    addLog(`"${CFG.channelName}" kanalına bağlandın.`);
    playTone('join');
    syncModeUI();
    startAudioLoop();
    discoverPeers();

    timerInterval = setInterval(() => {
      const s = Math.floor((Date.now() - connectStart) / 1000);
      const mm = String(Math.floor(s / 60)).padStart(2, '0');
      const ss = String(s % 60).padStart(2, '0');
      timerText.textContent = `· ${mm}:${ss}`;
    }, 1000);

    heartbeatInterval = setInterval(() => {
      broadcastState('ping');
      hbCount++;
      const now = Date.now();
      remotePeers.forEach((p, pid) => {
        try {
          const st = p.call && p.call.peerConnection && p.call.peerConnection.iceConnectionState;
          if (st === 'connected' || st === 'completed') p.lastSeen = now;
        } catch (e) {}
        if (p.connected && now - p.lastSeen > 16000) removePeer(pid);
      });
      if (hbCount % 2 === 0) discoverPeers();
    }, 4000);
  });

  peer.on('call', (incomingCall) => {
    if (!ALLOWED.has(incomingCall.peer)) { try { incomingCall.close(); } catch (e) {} return; }
    incomingCall.answer(processedDest.stream);
    setupMediaCall(incomingCall);
  });

  peer.on('connection', (dc) => {
    if (!ALLOWED.has(dc.peer)) { try { dc.close(); } catch (e) {} return; }
    setupDataConn(dc);
  });

  peer.on('error', (err) => {
    if (err.type === 'peer-unavailable') return;
    if (err.type === 'unavailable-id') {
      if (!isConnected && idRetry < 4) {
        idRetry++;
        addLog(`Kimlik meşgul, yeniden deneniyor (${idRetry}/4)…`);
        const lo = isListenOnly;
        try { peer.destroy(); } catch (e) {}
        peer = null;
        setTimeout(() => connectVoice(lo), 3000);
        return;
      }
      setStatus('error', 'Bu kanalda başka bir pencerede zaten bağlısın');
      addLog('Aynı hesap başka bir sekmede/pencerede bu ses kanalında aktif.');
      disconnectVoice(true);
      return;
    }
    addLog('Bağlantı uyarısı: ' + err.type);
  });
}

function disconnectVoice(silent) {
  if (isConnected) broadcastState('bye');
  isConnected = false;
  isListenOnly = false;
  pttHeld = false;
  pttTailActive = false;
  mySpeaking = false;
  if (tickTimer) { clearInterval(tickTimer); tickTimer = null; }
  if (timerInterval) clearInterval(timerInterval);
  if (heartbeatInterval) clearInterval(heartbeatInterval);
  timerText.textContent = '';

  remotePeers.forEach((p) => {
    try { if (p.audioEl) { p.audioEl.pause(); p.audioEl.srcObject = null; } } catch (e) {}
    try { if (p.call) p.call.close(); } catch (e) {}
    try { if (p.conn) p.conn.close(); } catch (e) {}
  });
  remotePeers.clear();

  if (peer) { try { peer.destroy(); } catch (e) {} peer = null; }
  if (rawStream) { rawStream.getTracks().forEach(t => t.stop()); rawStream = null; }
  if (micSourceNode) { try { micSourceNode.disconnect(); } catch (e) {} micSourceNode = null; }

  $('btnConnect').style.display = 'inline-flex';
  $('btnConnectListen').style.display = 'inline-flex';
  $('btnDisconnect').style.display = 'none';
  $('btnSyncPeers').style.display = 'none';
  $('btnEnableMic').style.display = 'none';
  $('btnPttHold').classList.remove('transmitting');
  $('meterFill').style.width = '0%';
  $('dbText').textContent = 'Sessiz';
  setStatus('', 'Bağlantı kesildi');
  if (!silent) {
    playTone('leave');
    addLog('Ses kanalından ayrıldın.');
  }
  renderPeers(true);
}

function pttPress() {
  if (!isConnected || isListenOnly || talkMode !== 'ptt' || isMuted || isDeafened) return;
  if (pttTailTimer) { clearTimeout(pttTailTimer); pttTailTimer = null; }
  if (!pttHeld) {
    pttHeld = true;
    pttTailActive = true;
    playTone('ptt_on');
    if (txGainNode && audioCtx) txGainNode.gain.setTargetAtTime(1.0, audioCtx.currentTime, 0.01);
    $('btnPttHold').classList.add('transmitting');
    $('pttMainLabel').textContent = '🔴 KONUŞUYORSUN…';
  }
}

function pttRelease() {
  if (!pttHeld) return;
  pttHeld = false;
  $('pttMainLabel').textContent = '🎙️ BASILI TUT VE KONUŞ';
  if (pttDelay > 0) {
    pttTailTimer = setTimeout(() => {
      pttTailActive = false;
      $('btnPttHold').classList.remove('transmitting');
      playTone('ptt_off');
    }, pttDelay);
  } else {
    pttTailActive = false;
    $('btnPttHold').classList.remove('transmitting');
    playTone('ptt_off');
  }
}

window.addEventListener('keydown', (e) => {
  if (recordingKey) {
    e.preventDefault();
    e.stopPropagation();
    if (e.code !== 'Escape') {
      pttKey = { code: e.code, label: formatKeyLabel(e) };
      localStorage.setItem('ekip_ptt_key', JSON.stringify(pttKey));
      addLog('Yeni Bas-Konuş tuşu atandı: ' + pttKey.label);
    }
    recordingKey = false;
    $('btnRecordKey').classList.remove('btn-recording');
    $('btnRecordKey').textContent = '⌨️ Tuş Ata';
    syncModeUI();
    return;
  }
  if (talkMode === 'ptt' && e.code === pttKey.code && !e.repeat) {
    const tag = (e.target && e.target.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (e.code === 'Space') e.preventDefault();
    pttPress();
  }
});

window.addEventListener('keyup', (e) => {
  if (talkMode === 'ptt' && e.code === pttKey.code) pttRelease();
});
window.addEventListener('blur', () => pttRelease());
window.addEventListener('beforeunload', () => disconnectVoice(true));

$('btnConnect').addEventListener('click', () => connectVoice(false));
$('btnConnectListen').addEventListener('click', () => connectVoice(true));
$('btnDisconnect').addEventListener('click', () => disconnectVoice(false));
$('btnSyncPeers').addEventListener('click', () => {
  addLog('Odadaki aktif üyeler taranıyor…');
  remotePeers.forEach(p => { p.lastTry = 0; });
  discoverPeers();
});

$('btnAlertListen').addEventListener('click', () => connectVoice(true));
$('btnAlertRetry').addEventListener('click', () => connectVoice(false));

$('btnEnableMic').addEventListener('click', async () => {
  hideAlert();
  try {
    await attachMicrophone();
    setStatus('connected', 'Bağlı · HD Ses');
    addLog('Mikrofon başarıyla etkinleştirildi!');
    syncModeUI();
  } catch (err) {
    const info = explainMicError(err);
    showAlert(info.html, info.showPop);
  }
});

const pttBtn = $('btnPttHold');
pttBtn.addEventListener('pointerdown', (e) => { e.preventDefault(); pttPress(); });
pttBtn.addEventListener('pointerup', () => pttRelease());
pttBtn.addEventListener('pointerleave', () => pttRelease());
pttBtn.addEventListener('pointercancel', () => pttRelease());

$('modePtt').addEventListener('click', () => { talkMode = 'ptt'; syncModeUI(); });
$('modeVad').addEventListener('click', () => { talkMode = 'vad'; pttRelease(); syncModeUI(); });

$('btnRecordKey').addEventListener('click', () => {
  recordingKey = true;
  $('btnRecordKey').classList.add('btn-recording');
  $('btnRecordKey').textContent = 'Tuşa bas (ESC iptal)…';
});

$('rangeDelay').addEventListener('input', (e) => {
  pttDelay = parseInt(e.target.value, 10);
  $('delayVal').textContent = pttDelay + ' ms';
  localStorage.setItem('ekip_ptt_delay', pttDelay);
});

$('rangeVad').addEventListener('input', (e) => {
  vadThreshold = parseInt(e.target.value, 10);
  $('vadVal').textContent = vadThreshold + '%';
  $('meterThresh').style.left = vadThreshold + '%';
  localStorage.setItem('ekip_vad_thresh', vadThreshold);
});

$('rangeGain').addEventListener('input', (e) => {
  micGainPct = parseInt(e.target.value, 10);
  $('gainVal').textContent = micGainPct + '%';
  localStorage.setItem('ekip_mic_gain', micGainPct);
  if (inputGainNode && audioCtx) {
    inputGainNode.gain.setTargetAtTime(micGainPct / 100, audioCtx.currentTime, 0.02);
  }
});

$('btnMute').addEventListener('click', () => {
  isMuted = !isMuted;
  if (isMuted) pttRelease();
  $('btnMute').classList.toggle('btn-active', isMuted);
  $('btnMute').textContent = isMuted ? '🔇 Mikrofon Kapalı' : '🎤 Mikrofon Açık';
  playTone('mute');
  broadcastState('state');
  renderPeers(true);
});

$('btnDeafen').addEventListener('click', () => {
  isDeafened = !isDeafened;
  if (isDeafened) {
    isMuted = true;
    pttRelease();
    $('btnMute').classList.add('btn-active');
    $('btnMute').textContent = '🔇 Mikrofon Kapalı';
  }
  $('btnDeafen').classList.toggle('btn-active', isDeafened);
  $('btnDeafen').textContent = isDeafened ? '🔕 Sağırlaştırıldı' : '🎧 Kulaklık Açık';
  playTone('mute');
  applyAllRemoteGains();
  broadcastState('state');
  renderPeers(true);
});

$('btnLoopback').addEventListener('click', () => {
  isLoopback = !isLoopback;
  $('btnLoopback').classList.toggle('btn-accent', isLoopback);
  $('btnLoopback').textContent = isLoopback ? '🔊 Test Aktif (Kapat)' : '🔊 Sesimi Test Et';
  if (loopbackGain && audioCtx) {
    loopbackGain.gain.setTargetAtTime(isLoopback ? 0.85 : 0, audioCtx.currentTime, 0.02);
  }
});

$('micSelect').addEventListener('change', async () => {
  if (isConnected && !isListenOnly) {
    addLog('Mikrofon değiştiriliyor…');
    try {
      await attachMicrophone();
      addLog('Yeni mikrofon aktif.');
    } catch (err) {
      addLog('Mikrofon değiştirilemedi: ' + err.name);
    }
  }
});

function openPopout() {
  if (isConnected) disconnectVoice(true);
  const blob = new Blob([CLEAN_HTML], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const w = window.open(url, 'ekip_voice_' + CFG.roomHash, 'width=1040,height=760,resizable=yes,scrollbars=yes');
  if (!w) {
    showAlert('<strong>Açılır pencere (pop-up) engellendi.</strong> Tarayıcının adres çubuğundan pop-up izni verip tekrar dene.', false);
  } else {
    addLog('Ses kanalı ayrı pencerede açıldı.');
  }
}
$('btnPopout').addEventListener('click', openPopout);
$('btnAlertPopout').addEventListener('click', openPopout);

$('vcTitle').textContent = `${CFG.channelName} · ${CFG.groupName}`;
if (window.opener) {
  $('btnPopout').style.display = 'none';
}
syncModeUI();
refreshMicList();
renderPeers(true);
</script>
</body>
</html>"""


def turn_ice_servers():
    ice = [
        {"urls": "stun:stun.l.google.com:19302"},
        {"urls": "stun:stun1.l.google.com:19302"},
        {"urls": "stun:global.stun.twilio.com:3478"},
    ]
    if os.environ.get("TURN_URL"):
        ice.append(
            {
                "urls": os.environ["TURN_URL"],
                "username": os.environ.get("TURN_USER", ""),
                "credential": os.environ.get("TURN_PASS", ""),
            }
        )
    return ice


def build_voice_studio_html(cfg: dict, accent_hex: str = "#5865f2") -> str:
    title = html.escape(f"{cfg['channelName']} — {cfg['groupName']}")
    safe_acc = accent_hex if re.match(r"^#[0-9a-fA-F]{6}$", accent_hex) else "#5865f2"
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    cfg_json = cfg_json.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    repl = {"__TITLE__": title, "__CFG_JSON__": cfg_json, "__ACCENT__": safe_acc}
    return re.sub(r"__TITLE__|__CFG_JSON__|__ACCENT__", lambda m: repl[m.group(0)], VOICE_STUDIO_TEMPLATE)


# =====================================================================
# DAVET KODU & OTURUM KONTROLÜ
# =====================================================================
if raw_inv := st.query_params.get("davet"):
    st.session_state["pending_invite"] = raw_inv.strip().upper()

me = me_()
active_theme_key = (me["theme"] if me and me["theme"] in THEMES else st.session_state.get("guest_theme", "aurora"))
inject_theme_css(active_theme_key)

# =====================================================================
# 0. GİRİŞ / KAYIT KARŞILAMA EKRANI
# =====================================================================
if not me:
    left_col, right_col = st.columns([1.45, 1], gap="large", vertical_alignment="center")
    with left_col:
        render_html("""
        <div class="hero-box">
          <div class="hero-badge">⚡ EKİP ÇALIŞMA ALANI · HEPSİ BİR ARADA</div>
          <h1 class="hero-title">Ekibinle sohbet et, sese gir ve projelerini tek yerden yönet.</h1>
          <p class="hero-desc">
            Discord tarzı kanallar, WhatsApp Web akıcılığında gruplanmış mesajlaşma ve tarayıcı içi gecikmesiz WebRTC bas-konuş ses odaları bir arada. Kurulum gerektirmez, saniyeler içinde ekibini toplayabilirsin.
          </p>
        </div>
        <div class="feat-grid" style="grid-template-columns: repeat(2, 1fr);">
          <div class="feat-card">
            <div class="feat-head">💬 Anlık Sohbet & Medya</div>
            <div class="feat-body">Mesaj yanıtlama, emoji tepkileri, sesli mesaj kaydı, fotoğraf ve dosya paylaşımı.</div>
          </div>
          <div class="feat-card">
            <div class="feat-head">🔊 Bas-Konuş Ses Odaları</div>
            <div class="feat-body">Tuş atamalı PTT, açık mikrofon veya mikrofonsuz dinleyici modu ile HD sesli iletişim.</div>
          </div>
          <div class="feat-card">
            <div class="feat-head">📋 Kanban Görev & Anketler</div>
            <div class="feat-body">İşleri kişilere ata, öncelik belirle ve ekip kararları için anketler başlat.</div>
          </div>
          <div class="feat-card">
            <div class="feat-head">📝 Ortak Notlar & Depo</div>
            <div class="feat-body">Markdown destekli ekip notları ve grup içi güvenli dosya paylaşım alanı.</div>
          </div>
        </div>
        """)

    with right_col:
        if pinv := st.session_state.get("pending_invite"):
            g_inv = q("SELECT name, icon FROM groups WHERE code=?", (pinv,), one=True)
            if g_inv:
                g_ico = g_inv["icon"] or "⚡"
                st.info(f"📩 **{g_ico} {g_inv['name']}** grubuna davet edildin! Katılmak için giriş yap veya hesap oluştur.")
        with st.container(border=True):
            st.markdown("### 👋 Hoş Geldin")
            st.caption("Başlamak için hesabına giriş yap veya 10 saniyede yeni hesap oluştur.")
            mode = st.radio("İşlem", ["🔑 Giriş Yap", "✨ Yeni Hesap Oluştur"], horizontal=True, label_visibility="collapsed")
            if mode == "🔑 Giriş Yap":
                with st.form("li"):
                    n = st.text_input("Kullanıcı adı", placeholder="ör. oguzhan")
                    p = st.text_input("Şifre", type="password", placeholder="••••••")
                    if st.form_submit_button("Giriş Yap", type="primary", use_container_width=True):
                        r = login(n, p)
                        if r == "RATE":
                            st.error("Çok fazla hatalı deneme. 5 dakika sonra tekrar dene.")
                        elif r:
                            st.session_state.update(uid=r[0], tok=r[1])
                            st.query_params["t"] = r[1]
                            rr()
                        else:
                            st.error("Kullanıcı adı veya şifre hatalı.")
            else:
                with st.form("re"):
                    n = st.text_input("Kullanıcı adı", key="rn", placeholder="2-24 karakter (harf, rakam, _)")
                    p = st.text_input("Şifre", type="password", key="rp", placeholder="En az 6 karakter")
                    if st.form_submit_button("Hesap Oluştur ve Başla", type="primary", use_container_width=True):
                        err = register(n, p)
                        if err:
                            st.error(err)
                        else:
                            r = login(n, p)
                            if r and r != "RATE":
                                st.session_state.update(uid=r[0], tok=r[1])
                                st.query_params["t"] = r[1]
                                rr()
        st.caption("🔒 Oturum bağlantını (adres çubuğundaki ?t=… kısmı) kimseyle paylaşma.")
    st.stop()

touch_seen(me["id"])
if time.time() - st.session_state.get("_vc_clean_ts", 0) > 20:
    st.session_state["_vc_clean_ts"] = time.time()
    cleanup_stale_voice()

if pinv := st.session_state.pop("pending_invite", None):
    st.query_params.pop("davet", None)
    if rate_limited(f"join:{me['id']}", limit=10, window=300):
        st.toast("⚠️ Çok fazla kod denemesi. Biraz bekle.")
    else:
        g_inv = q("SELECT * FROM groups WHERE code=?", (pinv,), one=True)
        if g_inv:
            q("INSERT OR IGNORE INTO members VALUES(?,?)", (g_inv["id"], me["id"]), w=True)
            st.query_params["g"] = str(g_inv["id"])
            st.session_state["_goto_g"] = g_inv["id"]
            st.session_state["page"] = "home"
            st.toast(f"🎉 '{g_inv['name']}' grubuna katıldın!")
        else:
            rate_hit(f"join:{me['id']}")
            st.toast("⚠️ Davet linki geçersiz veya yenilenmiş.")


# =====================================================================
# SOL MENÜDE SES KANALLARI (10 sn'de bir kendini yeniler + presence ping)
# =====================================================================
@st.fragment(run_every=10)
def sidebar_voice(gid_, code_, uid_):
    if st.session_state.get("in_vc_gid") == gid_:
        q("UPDATE voice_presence SET last_ping=? WHERE gid=? AND uid=?", (time.time(), gid_, uid_), w=True)
    vcs_ = ensure_voice_channels(gid_)
    vp_rows = q(
        "SELECT vp.vc_id, u.id, u.name FROM voice_presence vp JOIN users u ON u.id=vp.uid "
        "WHERE vp.gid=? AND vp.last_ping >= ? ORDER BY vp.joined_at",
        (gid_, time.time() - VOICE_TTL),
    )
    render_html("<div class='sb-cat'>SES KANALLARI</div>")
    active_vc_id = st.session_state.get("active_vc_id")
    for vc_ in vcs_:
        occ = [r for r in vp_rows if r["vc_id"] == vc_["id"]]
        lim_txt = f"  ({len(occ)}/{vc_['user_limit']})" if vc_["user_limit"] else (f"  ({len(occ)})" if occ else "")
        is_sel = st.session_state["page"] == "voice" and active_vc_id == vc_["id"]
        if st.button(f"🔊  {vc_['name']}{lim_txt}", key=f"vc_nav_{vc_['id']}", use_container_width=True, type="primary" if is_sel else "secondary"):
            already_in = any(r["id"] == uid_ for r in occ if r["vc_id"] == vc_["id"])
            if vc_["user_limit"] and len(occ) >= vc_["user_limit"] and not already_in:
                st.toast(f"⚠️ '{vc_['name']}' dolu ({vc_['user_limit']} kişi).")
            else:
                st.session_state["page"] = "voice"
                st.session_state["active_vc_id"] = vc_["id"]
                st.session_state["in_vc_gid"] = gid_
                vc_join(gid_, uid_, vc_["id"], make_peer_id(make_room_hash(code_, vc_["id"]), uid_))
                st.rerun()
        if occ:
            occ_html = "".join(
                f"<div class='vc-occ-item'><span class='vc-occ-dot'></span><span>{html.escape(r['name'])}</span></div>"
                for r in occ
            )
            render_html(f"<div class='vc-occ-list'>{occ_html}</div>")


# =====================================================================
# RAHAT & DÜZENLİ SOL MENÜ (NAVİGASYON)
# =====================================================================
groups = q("SELECT g.* FROM groups g JOIN members m ON m.gid=g.id WHERE m.uid=? ORDER BY g.name", (me["id"],))
if "page" not in st.session_state:
    st.session_state["page"] = "home"
if "show_members" not in st.session_state:
    st.session_state["show_members"] = True

with st.sidebar:
    ids = [g["id"] for g in groups]
    if "_goto_g" in st.session_state:
        st.session_state["gsel"] = st.session_state.pop("_goto_g")
    if st.session_state.get("gsel") not in ids:
        st.session_state.pop("gsel", None)
    if ids:
        want = qp_int("g", 0)
        idx = ids.index(want) if want in ids else 0
        gid = st.selectbox(
            "AKTİF GRUP / SUNUCU",
            ids,
            index=idx,
            key="gsel",
            format_func=lambda i: (next((g["icon"] or "⚡") for g in groups if g["id"] == i) + "  " + next(g["name"] for g in groups if g["id"] == i)),
        )
        st.query_params["g"] = str(gid)
    else:
        gid = None

    c_new, c_join = st.columns(2)
    with c_new.popover("➕ Grup Kur", use_container_width=True):
        with st.form("ng", clear_on_submit=True):
            gn = st.text_input("Grup adı", placeholder="ör. Proje Ekibi", max_chars=60)
            gico = st.selectbox("Sunucu İkonu", GROUP_ICONS, index=0)
            if st.form_submit_button("Oluştur", type="primary", use_container_width=True) and gn.strip():
                new_id = q(
                    "INSERT INTO groups(name,code,owner,created,notice,icon) VALUES(?,?,?,?,?,?)",
                    (gn.strip(), new_group_code(), me["id"], time.time(), "", gico),
                    w=True,
                )
                q("INSERT INTO members VALUES(?,?)", (new_id, me["id"]), w=True)
                ensure_voice_channels(new_id)
                st.query_params["g"] = str(new_id)
                st.session_state["_goto_g"] = new_id
                st.session_state["page"] = "home"
                rr()

    with c_join.popover("🔗 Koda Katıl", use_container_width=True):
        with st.form("jg", clear_on_submit=True):
            cd = st.text_input("Grup kodu", placeholder="ör. A1B2C3D4E5")
            if st.form_submit_button("Katıl", type="primary", use_container_width=True):
                jk = f"join:{me['id']}"
                if rate_limited(jk, limit=10, window=300):
                    st.error("Çok fazla deneme. Birkaç dakika sonra tekrar dene.")
                else:
                    g = q("SELECT * FROM groups WHERE code=?", (cd.strip().upper(),), one=True)
                    if g:
                        q("INSERT OR IGNORE INTO members VALUES(?,?)", (g["id"], me["id"]), w=True)
                        st.query_params["g"] = str(g["id"])
                        st.session_state["_goto_g"] = g["id"]
                        st.session_state["page"] = "home"
                        rr()
                    else:
                        rate_hit(jk)
                        st.error("Kod bulunamadı.")

    if gid is not None:
        G_sb = next(g for g in groups if g["id"] == gid)
        is_owner_sb = G_sb["owner"] == me["id"]

        open_tasks = q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND status!='done'", (gid,), one=True)["c"]
        polls_cnt = q("SELECT COUNT(*) c FROM polls WHERE gid=?", (gid,), one=True)["c"]
        notes_cnt = q("SELECT COUNT(*) c FROM notes WHERE gid=?", (gid,), one=True)["c"]
        files_cnt = q("SELECT COUNT(*) c FROM files WHERE gid=?", (gid,), one=True)["c"]

        render_html("<div class='sb-cat'>GENEL</div>")
        for key, label in [
            ("home", "🏠  Genel Karşılama"),
            ("chat", "💬  Sohbet"),
        ]:
            active = st.session_state["page"] == key
            if st.button(label, key=f"nav_{key}", use_container_width=True, type="primary" if active else "secondary"):
                st.session_state["page"] = key
                rr()

        render_html("<div class='sb-cat'>ÇALIŞMA ALANI</div>")
        work_items = [
            ("tasks", f"📋  Görevler ({open_tasks})" if open_tasks else "📋  Görevler"),
            ("polls", f"📊  Anketler ({polls_cnt})" if polls_cnt else "📊  Anketler"),
            ("notes", f"📝  Notlar ({notes_cnt})" if notes_cnt else "📝  Notlar"),
            ("files", f"📁  Dosyalar ({files_cnt})" if files_cnt else "📁  Dosyalar"),
        ]
        for key, label in work_items:
            active = st.session_state["page"] == key
            if st.button(label, key=f"nav_{key}", use_container_width=True, type="primary" if active else "secondary"):
                st.session_state["page"] = key
                rr()

        sidebar_voice(gid, G_sb["code"], me["id"])

        if is_owner_sb:
            with st.popover("➕ Ses Kanalı Ekle", use_container_width=True):
                with st.form("add_vc_form", clear_on_submit=True):
                    vname = st.text_input("Kanal adı", placeholder="ör. Toplantı Odası", max_chars=40)
                    vlim = st.number_input("Kişi limiti (0 = sınırsız)", min_value=0, max_value=50, value=0)
                    if st.form_submit_button("Ekle", type="primary", use_container_width=True) and vname.strip():
                        q(
                            "INSERT INTO voice_channels(gid,name,user_limit,created) VALUES(?,?,?,?)",
                            (gid, vname.strip(), int(vlim), time.time()),
                            w=True,
                        )
                        rr()

        render_html("<div class='sb-cat'>YÖNETİM & YARDIM</div>")
        if st.button(
            "👥  Üyeler & Davet",
            key="nav_members",
            use_container_width=True,
            type="primary" if st.session_state["page"] == "members" else "secondary",
        ):
            st.session_state["page"] = "members"
            rr()
        if st.button(
            "❓  Nasıl Kullanılır?",
            key="nav_guide",
            use_container_width=True,
            type="primary" if st.session_state["page"] == "guide" else "secondary",
        ):
            st.session_state["page"] = "guide"
            rr()

    st.divider()

    my_col = ucolor(me["id"])
    my_init = html.escape(me["name"][0].upper())
    my_status = html.escape(me["status_text"] or "Çevrimiçi")
    render_html(f"""
    <div class="user-panel">
      <div class="avatar-wrap">
        <div class="avatar-circle" style="background:{my_col};">{my_init}</div>
        <span class="dot-on"></span>
      </div>
      <div style="overflow:hidden; flex:1;">
        <div style="font-weight:600; font-size:0.86rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(me['name'])}</div>
        <div style="font-size:0.72rem; color:#94a3b8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{my_status}</div>
      </div>
    </div>
    """)

    u_c1, u_c2, u_c3 = st.columns(3)
    with u_c1.popover("✏️ Durum", use_container_width=True):
        with st.form("st_form"):
            st_txt = st.text_input("Özel durumun", value=me["status_text"] or "", placeholder="ör. Kod yazıyor…", max_chars=40)
            if st.form_submit_button("Kaydet", type="primary", use_container_width=True):
                q("UPDATE users SET status_text=? WHERE id=?", (st_txt.strip(), me["id"]), w=True)
                rr()
    with u_c2.popover("🎨 Tema", use_container_width=True):
        theme_keys = list(THEMES.keys())
        cur_t_idx = theme_keys.index(active_theme_key) if active_theme_key in theme_keys else 0
        sel_theme = st.selectbox(
            "Arayüz Teması",
            theme_keys,
            index=cur_t_idx,
            format_func=lambda k: THEMES[k]["label"],
        )
        if st.button("Temayı Uygula", type="primary", use_container_width=True):
            q("UPDATE users SET theme=? WHERE id=?", (sel_theme, me["id"]), w=True)
            rr()
    if u_c3.button("🚪 Çıkış", use_container_width=True):
        q("DELETE FROM voice_presence WHERE uid=?", (me["id"],), w=True)
        q("DELETE FROM sessions WHERE token=?", (th(st.session_state.get("tok", "")),), w=True)
        st.session_state.clear()
        st.query_params.clear()
        rr()

# =====================================================================
# GRUP YOKSA İNTERAKTİF KARŞILAMA & HIZLI BAŞLANGIÇ MERKEZİ
# =====================================================================
if gid is None:
    render_html(f"""
    <div class="hero-box">
      <div class="hero-badge">👋 HOŞ GELDİN, {html.escape(me['name'].upper())}</div>
      <h1 class="hero-title">Ekip Alanı'na Hazırsın! Nereden Başlamak İstersin?</h1>
      <p class="hero-desc">
        Henüz bir çalışma grubuna üye değilsin. Aşağıdan <strong>kendi grubunu kurabilir</strong> veya arkadaşından aldığın <strong>davet kodunu girerek</strong> mevcut bir ekibe anında katılabilirsin.
      </p>
    </div>
    """)

    act_c1, act_c2 = st.columns(2, gap="medium")
    with act_c1:
        with st.container(border=True):
            st.markdown("### 🚀 Yeni Çalışma Grubu Kur")
            st.caption("Kendi sunucunu oluştur; sohbet, ses kanalları, görevler ve dosyalar otomatik hazırlansın.")
            with st.form("welcome_new_group", clear_on_submit=True):
                w_gname = st.text_input("Grup / Ekip Adı", placeholder="ör. Yazılım Ekibi, Oyun Tayfası…", max_chars=60)
                w_gicon = st.selectbox("Grup İkonu Seç", GROUP_ICONS, index=0)
                if st.form_submit_button("✨ Grubu Oluştur ve Başla", type="primary", use_container_width=True):
                    if w_gname.strip():
                        new_id = q(
                            "INSERT INTO groups(name,code,owner,created,notice,icon) VALUES(?,?,?,?,?,?)",
                            (w_gname.strip(), new_group_code(), me["id"], time.time(), "", w_gicon),
                            w=True,
                        )
                        q("INSERT INTO members VALUES(?,?)", (new_id, me["id"]), w=True)
                        ensure_voice_channels(new_id)
                        st.query_params["g"] = str(new_id)
                        st.session_state["_goto_g"] = new_id
                        st.session_state["page"] = "home"
                        rr()
                    else:
                        st.error("Lütfen bir grup adı yaz.")

    with act_c2:
        with st.container(border=True):
            st.markdown("### 🔗 Davet Koduyla Gruba Katıl")
            st.caption("Arkadaşının paylaştığı 10 haneli grup kodunu aşağıya yapıştırarak ekibe katıl.")
            with st.form("welcome_join_group", clear_on_submit=True):
                w_code = st.text_input("Grup Davet Kodu", placeholder="ör. A1B2C3D4E5")
                st.caption("💡 Eğer arkadaşın sana tam bir davet linki attıysa doğrudan o linke tıklaman yeterli.")
                if st.form_submit_button("🚪 Gruba Katıl", type="primary", use_container_width=True):
                    jk = f"join:{me['id']}"
                    if rate_limited(jk, limit=10, window=300):
                        st.error("Çok fazla deneme. Birkaç dakika sonra tekrar dene.")
                    else:
                        g_found = q("SELECT * FROM groups WHERE code=?", (w_code.strip().upper(),), one=True)
                        if g_found:
                            q("INSERT OR IGNORE INTO members VALUES(?,?)", (g_found["id"], me["id"]), w=True)
                            st.query_params["g"] = str(g_found["id"])
                            st.session_state["_goto_g"] = g_found["id"]
                            st.session_state["page"] = "home"
                            rr()
                        else:
                            rate_hit(jk)
                            st.error("Bu koda ait bir grup bulunamadı. Kodu kontrol et.")

    st.markdown("#### 🧭 Ekip Alanı Nasıl Çalışır?")
    render_guide_content()
    st.stop()

G = next(g for g in groups if g["id"] == gid)
g_icon = G["icon"] or "⚡"
is_owner = G["owner"] == me["id"]
cnt_mem = q("SELECT COUNT(*) c FROM members WHERE gid=?", (gid,), one=True)["c"]
page = st.session_state["page"]

# =====================================================================
# 0. GENEL KARŞILAMA & ÖZET EKRANI (ANA SAYFA)
# =====================================================================
if page == "home":
    now_ts = time.time()
    msg_cnt = q("SELECT COUNT(*) c FROM messages WHERE gid=?", (gid,), one=True)["c"]
    task_rows = q("SELECT status FROM tasks WHERE gid=?", (gid,))
    open_t = sum(1 for r in task_rows if r["status"] != "done")
    done_t = sum(1 for r in task_rows if r["status"] == "done")
    poll_cnt = q("SELECT COUNT(*) c FROM polls WHERE gid=?", (gid,), one=True)["c"]
    note_cnt = q("SELECT COUNT(*) c FROM notes WHERE gid=?", (gid,), one=True)["c"]
    file_cnt = q("SELECT COUNT(*) c FROM files WHERE gid=?", (gid,), one=True)["c"]
    online_cnt = q(
        "SELECT COUNT(*) c FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? AND u.last_seen >= ?",
        (gid, now_ts - 120),
        one=True,
    )["c"]
    vc_active = q(
        "SELECT u.name, vc.id AS vc_id, vc.name AS vc_name FROM voice_presence vp "
        "JOIN users u ON u.id=vp.uid JOIN voice_channels vc ON vc.id=vp.vc_id "
        "WHERE vp.gid=? AND vp.last_ping >= ? ORDER BY vp.joined_at",
        (gid, now_ts - VOICE_TTL),
    )

    render_html(f"""
    <div class="hero-box">
      <div class="hero-badge">{html.escape(g_icon)} {html.escape(G['name'].upper())} · ÇALIŞMA ALANI</div>
      <h1 class="hero-title">Hoş geldin, {html.escape(me['name'])} 👋</h1>
      <p class="hero-desc">
        Ekibinin canlı durumunu buradan görebilir, aşağıdaki hızlı erişim kartlarından veya sol menüden istediğin kanala tek tıkla geçebilirsin.
      </p>
    </div>
    """)

    hb1, hb2, hb3 = st.columns(3)
    if hb1.button("💬 Sohbete Geç", type="primary", use_container_width=True):
        st.session_state["page"] = "chat"
        rr()
    if hb2.button("🔊 Ses Kanallarına Git", use_container_width=True):
        st.session_state["page"] = "voice"
        rr()
    if hb3.button("🔗 Ekip Arkadaşı Davet Et", use_container_width=True):
        st.session_state["page"] = "members"
        rr()

    st.write("")
    if G["notice"]:
        render_html(f"<div class='notice-bar'>📌 <strong>Sabit Grup Duyurusu:</strong> {html.escape(G['notice'])}</div>")

    vc_names_txt = ", ".join(r["name"] for r in vc_active) if vc_active else "Şu an ses odası boş"
    render_html(f"""
    <div class="kpi-grid">
      <div class="kpi-box">
        <div class="kpi-title">Çevrimiçi Üyeler</div>
        <div class="kpi-num">{online_cnt} / {cnt_mem}</div>
        <div class="kpi-sub">Aktif grup üyesi</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-title">Ses Kanalları</div>
        <div class="kpi-num">{len(vc_active)} Kişi</div>
        <div class="kpi-sub">{html.escape(vc_names_txt[:36])}</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-title">Açık Görevler</div>
        <div class="kpi-num">{open_t}</div>
        <div class="kpi-sub">{done_t} görev tamamlandı</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-title">İçerik & Paylaşım</div>
        <div class="kpi-num">{msg_cnt} Mesaj</div>
        <div class="kpi-sub">{note_cnt} not · {file_cnt} dosya</div>
      </div>
    </div>
    """)

    if vc_active:
        with st.container(border=True):
            vc_c1, vc_c2 = st.columns([4.5, 1.5], vertical_alignment="center")
            in_str = ", ".join(f"**{r['name']}** ({r['vc_name']})" for r in vc_active)
            vc_c1.markdown(f"🟢 **Şu an seste olanlar:** {in_str}")
            if vc_c2.button("🔊 Yanlarına Katıl", type="primary", use_container_width=True):
                first_vc_id = vc_active[0]["vc_id"]
                st.session_state["page"] = "voice"
                st.session_state["active_vc_id"] = first_vc_id
                st.session_state["in_vc_gid"] = gid
                vc_join(gid, me["id"], first_vc_id, make_peer_id(make_room_hash(G["code"], first_vc_id), me["id"]))
                rr()

    st.markdown("#### 🧭 Hızlı Kanal Erişimi")
    qc1, qc2, qc3 = st.columns(3)
    with qc1.container(border=True):
        st.markdown("##### 💬 Sohbet Kanalı")
        st.caption("Mesajlaşma, yanıtlama, emoji tepkileri, fotoğraf ve sesli mesaj gönderimi.")
        if st.button(f"Sohbeti Aç ({msg_cnt})", key="go_chat", use_container_width=True):
            st.session_state["page"] = "chat"
            rr()
    with qc2.container(border=True):
        st.markdown("##### 🔊 Canlı Ses Odaları")
        st.caption("Bas-Konuş (V tuşu), açık mikrofon veya mikrofonsuz dinleyici modu.")
        if st.button("Ses Stüdyosunu Aç", key="go_voice", use_container_width=True):
            st.session_state["page"] = "voice"
            rr()
    with qc3.container(border=True):
        st.markdown("##### 📋 Görev Panosu")
        st.caption("Yapılacak, sürüyor ve tamamlanan işleri ekip üyelerine ata ve takip et.")
        if st.button(f"Görevlere Git ({open_t} açık)", key="go_tasks", use_container_width=True):
            st.session_state["page"] = "tasks"
            rr()

    qc4, qc5, qc6 = st.columns(3)
    with qc4.container(border=True):
        st.markdown("##### 📊 Anketler")
        st.caption("Toplantı saati veya ekip kararları için hızlı oylamalar başlat.")
        if st.button(f"Anketlere Bak ({poll_cnt})", key="go_polls", use_container_width=True):
            st.session_state["page"] = "polls"
            rr()
    with qc5.container(border=True):
        st.markdown("##### 📝 Ortak Notlar")
        st.caption("Markdown destekli toplantı notları, bağlantılar ve ekip kuralları.")
        if st.button(f"Notları Aç ({note_cnt})", key="go_notes", use_container_width=True):
            st.session_state["page"] = "notes"
            rr()
    with qc6.container(border=True):
        st.markdown("##### 📁 Dosya Deposu")
        st.caption("Proje dosyalarını, görselleri ve belgeleri tek yerde sakla.")
        if st.button(f"Dosyalara Git ({file_cnt})", key="go_files", use_container_width=True):
            st.session_state["page"] = "files"
            rr()

    is_fresh_group = (msg_cnt == 0 and len(task_rows) == 0)
    with st.expander("📖 İlk Defa mı Kullanıyorsun? 3 Adımda Hızlı Rehber", expanded=is_fresh_group):
        render_guide_content()

# =====================================================================
# 1. SOHBET (GRUPLANMIŞ MESAJ AKIŞI + SADE ARAÇ ÇUBUĞU)
# =====================================================================
elif page == "chat":
    search_q = ""
    h_left, h_tools = st.columns([2.8, 3.2], vertical_alignment="center")
    with h_left:
        render_html(f"""
        <div class="channel-bar" style="margin-bottom:0;">
          <div class="channel-title">
            <span class="channel-hash">💬</span>
            <h2>Sohbet</h2>
            <span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span>
          </div>
          <span class="pill">👥 {cnt_mem}</span>
        </div>
        """)
    with h_tools:
        t1, t2, t3, t4 = st.columns(4)
        with t1.popover("📎 Paylaş", help="Dosya, fotoğraf veya sesli mesaj gönder", use_container_width=True):
            tab_f, tab_a = st.tabs(["📁 Dosya / Foto", "🎤 Sesli Mesaj"])
            with tab_f:
                with st.form(f"chat_up_{gid}", clear_on_submit=True):
                    c_file = st.file_uploader("Dosya veya fotoğraf seç", key=f"cf_{gid}_{st.session_state.get('cfn', 0)}")
                    c_cap = st.text_input("Açıklama", placeholder="İsteğe bağlı mesaj…", max_chars=500)
                    if st.form_submit_button("Gönder", type="primary", use_container_width=True) and c_file:
                        err = upload_error(gid, c_file.name, c_file.size)
                        if err:
                            st.error(err)
                        else:
                            fid = save_uploaded_file(gid, me["id"], c_file)
                            q(
                                "INSERT INTO messages(gid,uid,text,ts,reply_to,file_id) VALUES(?,?,?,?,?,?)",
                                (gid, me["id"], c_cap.strip(), time.time(), st.session_state.pop(f"reply_{gid}", None), fid),
                                w=True,
                            )
                            st.session_state["cfn"] = st.session_state.get("cfn", 0) + 1
                            rr()
            with tab_a:
                if hasattr(st, "audio_input"):
                    aud = st.audio_input("Ses kaydı al", key=f"aud_{gid}_{st.session_state.get('audn', 0)}")
                    if aud is not None and st.button("📤 Sesli Mesajı Gönder", type="primary", use_container_width=True):
                        raw_aud = aud.getvalue()
                        err = upload_error(gid, "sesli.wav", len(raw_aud))
                        if err:
                            st.error(err)
                        else:
                            fid = save_raw_bytes_file(gid, me["id"], f"sesli-mesaj-{int(time.time())}.wav", raw_aud)
                            q(
                                "INSERT INTO messages(gid,uid,text,ts,reply_to,file_id) VALUES(?,?,?,?,?,?)",
                                (gid, me["id"], "", time.time(), st.session_state.pop(f"reply_{gid}", None), fid),
                                w=True,
                            )
                            st.session_state["audn"] = st.session_state.get("audn", 0) + 1
                            rr()
                else:
                    st.caption("Canlı ses için sol menüdeki **🔊 Ses Kanalları**nı kullanabilirsin.")

        with t2.popover("↩️ İşlem", help="Mesaj yanıtla, emoji tepkisi ver veya sil", use_container_width=True):
            recent_m = q("SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 15", (gid,))
            if not recent_m:
                st.caption("Henüz mesaj yok.")
            else:
                rm_names = {r["id"]: r["name"] for r in q(
                    "SELECT id, name FROM users WHERE id IN (%s)" % ",".join("?" * len({m["uid"] for m in recent_m})),
                    tuple({m["uid"] for m in recent_m}),
                )}
                sel_id = st.selectbox(
                    "Mesaj seç",
                    [m["id"] for m in recent_m],
                    format_func=lambda mid: next(
                        f"{rm_names.get(m['uid'], 'Kullanıcı')} ({fmt_hm(m['ts'])}): {(m['text'] or '📎 Medya')[:34]}"
                        for m in recent_m if m["id"] == mid
                    ),
                )
                sel_obj = next(m for m in recent_m if m["id"] == sel_id)
                st.caption("Hızlı emoji tepkisi:")
                rc = st.columns(len(REACTION_EMOJIS))
                for idx_e, em in enumerate(REACTION_EMOJIS):
                    if rc[idx_e].button(em, key=f"rx_{sel_id}_{idx_e}", use_container_width=True):
                        exists = q(
                            "SELECT 1 FROM message_reactions WHERE mid=? AND uid=? AND emoji=?",
                            (sel_id, me["id"], em),
                            one=True,
                        )
                        if exists:
                            q("DELETE FROM message_reactions WHERE mid=? AND uid=? AND emoji=?", (sel_id, me["id"], em), w=True)
                        else:
                            q("INSERT OR IGNORE INTO message_reactions(mid,uid,emoji) VALUES(?,?,?)", (sel_id, me["id"], em), w=True)
                        rr()
                b_rep, b_del = st.columns(2)
                if b_rep.button("↩️ Yanıtla", use_container_width=True, type="primary"):
                    st.session_state[f"reply_{gid}"] = sel_id
                    rr()
                if (sel_obj["uid"] == me["id"] or is_owner) and b_del.button("🗑 Sil", use_container_width=True):
                    q("DELETE FROM message_reactions WHERE mid=?", (sel_id,), w=True)
                    q("DELETE FROM messages WHERE id=? AND gid=?", (sel_id, gid), w=True)
                    rr()

        with t3.popover("🔍 Ara", help="Mesajlarda ara", use_container_width=True):
            search_q = st.text_input("Sohbette ara", placeholder="Kelime yaz…", key=f"sq_{gid}")

        if t4.button("👥 Üyeler", help="Sağ üye panelini aç/kapat", use_container_width=True, type="primary" if st.session_state["show_members"] else "secondary"):
            st.session_state["show_members"] = not st.session_state["show_members"]
            rr()

    if G["notice"]:
        render_html(f"<div class='notice-bar' style='margin-top:8px;'>📌 <strong>Sabit Duyuru:</strong> {html.escape(G['notice'])}</div>")

    @st.fragment(run_every=3)
    def live_chat_area(sq_text, show_mem_panel):
        touch_seen(me["id"])
        if show_mem_panel:
            col_chat, col_mem = st.columns([3.7, 1.15])
        else:
            col_chat = st.container()
            col_mem = None

        with col_chat:
            box = st.container(height=510, border=True)
            if sq_text.strip():
                pat = sq_text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                ms = list(reversed(q(
                    "SELECT * FROM messages WHERE gid=? AND text LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT 100",
                    (gid, f"%{pat}%"),
                )))
            else:
                ms = q("SELECT * FROM (SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 150) ORDER BY id", (gid,))

            last_id = ms[-1]["id"] if ms else 0
            with box:
                if not ms:
                    st.caption("Henüz mesaj yok. İlk mesajı aşağıdan yazabilirsin 👋")
                else:
                    uids = list({m["uid"] for m in ms})
                    u_map = {r["id"]: r["name"] for r in q(
                        "SELECT id, name FROM users WHERE id IN (%s)" % ",".join("?" * len(uids)), tuple(uids)
                    )}
                    mention_names = {r["name"].lower() for r in q(
                        "SELECT u.name FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=?", (gid,)
                    )}
                    f_map = {r["id"]: r for r in q("SELECT * FROM files WHERE gid=?", (gid,))}
                    m_map = {m["id"]: m for m in ms}
                    r_map = {}
                    for rx in q(
                        "SELECT r.mid, r.emoji, COUNT(*) c FROM message_reactions r JOIN messages m ON m.id=r.mid "
                        "WHERE m.gid=? GROUP BY r.mid, r.emoji",
                        (gid,),
                    ):
                        r_map.setdefault(rx["mid"], []).append((rx["emoji"], rx["c"]))

                    parts = ['<div class="chat-canvas" id="ekip-chat-canvas">']
                    last_day = None
                    prev_uid = None
                    prev_ts = 0.0
                    for m in ms:
                        dl = day_label(m["ts"])
                        if dl != last_day:
                            parts.append(f'<div class="date-sep"><span>{dl}</span></div>')
                            last_day = dl
                            prev_uid = None

                        # Aynı kişi 5 dakika içinde art arda yazdıysa balonları grupla (kalabalığı önler)
                        is_grouped = (prev_uid == m["uid"]) and ((m["ts"] - prev_ts) <= 300)
                        prev_uid = m["uid"]
                        prev_ts = m["ts"]

                        mine = m["uid"] == me["id"]
                        name = u_map.get(m["uid"], "Kullanıcı")
                        col = ucolor(m["uid"])
                        init_ch = html.escape(name[0].upper()) if name else "?"
                        safe_name = html.escape(name)
                        hm = fmt_hm(m["ts"])
                        grp_cls = " grouped" if is_grouped else ""

                        quote_html = ""
                        if m["reply_to"]:
                            ref = m_map.get(m["reply_to"]) or q("SELECT * FROM messages WHERE id=? AND gid=?", (m["reply_to"], gid), one=True)
                            if ref:
                                ref_name = html.escape(u_map.get(ref["uid"]) or uname(ref["uid"]))
                                ref_txt = html.escape((ref["text"] or "📎 Medya")[:75])
                                quote_html = f'<div class="msg-quote"><strong>{ref_name}</strong><br>{ref_txt}</div>'
                            else:
                                quote_html = '<div class="msg-quote"><em>Silinmiş mesaj</em></div>'

                        att_html = ""
                        if m["file_id"] and m["file_id"] in f_map:
                            fobj = f_map[m["file_id"]]
                            fpath = UP / fobj["path"]
                            ext = Path(fobj["name"]).suffix.lower()
                            if ext in IMG_EXTS:
                                uri = media_data_uri(fpath, IMG_EXTS, 2_500_000)
                                att_html = f'<img src="{uri}" class="chat-img" />' if uri else f'<div class="chat-file-chip">🖼️ {html.escape(fobj["name"])}</div>'
                            elif ext in AUDIO_EXTS:
                                uri = media_data_uri(fpath, AUDIO_EXTS, 3_500_000)
                                att_html = f'<audio controls class="chat-audio" src="{uri}"></audio>' if uri else f'<div class="chat-file-chip">🎤 {html.escape(fobj["name"])}</div>'
                            else:
                                att_html = f'<div class="chat-file-chip">📎 {html.escape(fobj["name"])}</div>'

                        body_html = f'<div class="msg-body">{format_chat_text(m["text"], mention_names)}</div>' if m["text"] else ""

                        react_html = ""
                        if m["id"] in r_map:
                            chips = "".join(f'<span class="react-chip">{em} {cnt}</span>' for em, cnt in r_map[m["id"]])
                            react_html = f'<div class="msg-reacts">{chips}</div>'

                        if mine:
                            author_html = "" if is_grouped else f'<div class="msg-author" style="color:#5eead4;">{safe_name} (Sen)</div>'
                            parts.append(
                                f'<div class="msg-row mine{grp_cls}">'
                                f'<div class="msg-bubble mine{grp_cls}">'
                                f'{author_html}'
                                f'{quote_html}{body_html}{att_html}{react_html}'
                                f'<div class="msg-foot"><span>{hm}</span><span class="ticks">✓✓</span></div>'
                                f'</div></div>'
                            )
                        else:
                            avatar_html = '<div class="msg-avatar-spacer"></div>' if is_grouped else f'<div class="msg-avatar" style="background:{col};">{init_ch}</div>'
                            author_html = "" if is_grouped else f'<div class="msg-author" style="color:{col};">{safe_name}</div>'
                            parts.append(
                                f'<div class="msg-row other{grp_cls}">'
                                f'{avatar_html}'
                                f'<div class="msg-bubble other{grp_cls}">'
                                f'{author_html}'
                                f'{quote_html}{body_html}{att_html}{react_html}'
                                f'<div class="msg-foot"><span>{hm}</span></div>'
                                f'</div></div>'
                            )
                    parts.append("</div>")
                    render_html("\n".join(parts))

            if ms and not sq_text.strip():
                components.html(
                    f"""<!--{last_id}--><script>
                    try {{
                      const c = window.parent.document.getElementById('ekip-chat-canvas');
                      let p = c;
                      while (p && p.scrollHeight <= p.clientHeight + 2) p = p.parentElement;
                      if (p) p.scrollTop = p.scrollHeight;
                    }} catch (e) {{}}
                    </script>""",
                    height=0,
                )

        if col_mem is not None:
            with col_mem:
                with st.container(height=510, border=True):
                    now_ts = time.time()
                    mems = q(
                        "SELECT u.id, u.name, u.last_seen, u.status_text FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name",
                        (gid,),
                    )
                    in_vc = {r["uid"]: r["vc_id"] for r in q(
                        "SELECT uid, vc_id FROM voice_presence WHERE gid=? AND last_ping >= ?", (gid, now_ts - VOICE_TTL)
                    )}
                    online = [r for r in mems if (now_ts - (r["last_seen"] or 0)) <= 120]
                    offline = [r for r in mems if (now_ts - (r["last_seen"] or 0)) > 120]

                    m_parts = [f'<div class="m-sec">Çevrimiçi — {len(online)}</div>']
                    for r in online:
                        col = ucolor(r["id"])
                        ich = html.escape(r["name"][0].upper())
                        crown = " 👑" if r["id"] == G["owner"] else ""
                        vc_icon = " 🔊" if r["id"] in in_vc else ""
                        st_sub = html.escape(r["status_text"] or ("Ses kanalında" if r["id"] in in_vc else "Aktif"))
                        m_parts.append(
                            f'<div class="m-row">'
                            f'<div class="avatar-wrap"><div class="avatar-circle" style="background:{col};">{ich}</div><span class="dot-on"></span></div>'
                            f'<div><div class="m-name">{html.escape(r["name"])}{crown}{vc_icon}</div><div class="m-sub">{st_sub}</div></div>'
                            f'</div>'
                        )
                    if offline:
                        m_parts.append(f'<div class="m-sec">Çevrimdışı — {len(offline)}</div>')
                        for r in offline:
                            col = ucolor(r["id"])
                            ich = html.escape(r["name"][0].upper())
                            crown = " 👑" if r["id"] == G["owner"] else ""
                            ls = f"Son: {fmt_dt(r['last_seen'])}" if r["last_seen"] else "Çevrimdışı"
                            m_parts.append(
                                f'<div class="m-row" style="opacity:0.58;">'
                                f'<div class="avatar-wrap"><div class="avatar-circle" style="background:{col};">{ich}</div><span class="dot-off"></span></div>'
                                f'<div><div class="m-name">{html.escape(r["name"])}{crown}</div><div class="m-sub">{ls}</div></div>'
                                f'</div>'
                            )
                    render_html("\n".join(m_parts))

    live_chat_area(search_q, st.session_state["show_members"])

    rep_id = st.session_state.get(f"reply_{gid}")
    if rep_id:
        ref = q("SELECT * FROM messages WHERE id=? AND gid=?", (rep_id, gid), one=True)
        if ref:
            rc1, rc2 = st.columns([8, 1])
            with rc1:
                render_html(
                    f"<div class='reply-banner'>↩️ <strong>{html.escape(uname(ref['uid']))}</strong> yanıtlanıyor: "
                    f"{html.escape((ref['text'] or '📎 Medya')[:90])}</div>"
                )
            if rc2.button("✖", key=f"creply_{gid}", use_container_width=True):
                st.session_state.pop(f"reply_{gid}", None)
                rr()

    if (msg := st.chat_input("Mesaj yaz… (@isim ile etiketleyebilirsin)", key=f"ci_{gid}")) and msg.strip():
        q(
            "INSERT INTO messages(gid,uid,text,ts,reply_to,file_id) VALUES(?,?,?,?,?,?)",
            (gid, me["id"], msg.strip()[:MAX_MSG_LEN], time.time(), st.session_state.pop(f"reply_{gid}", None), None),
            w=True,
        )
        rr()

# =====================================================================
# 2. SES KANALI (WEBRTC + TUŞ ATAMALI BAS-KONUŞ + DİNLEYİCİ MODU)
# =====================================================================
elif page == "voice":
    vcs = ensure_voice_channels(gid)
    vc_id = st.session_state.get("active_vc_id") or vcs[0]["id"]
    vc = next((v for v in vcs if v["id"] == vc_id), vcs[0])
    st.session_state["active_vc_id"] = vc["id"]

    rhash = make_room_hash(G["code"], vc["id"])
    my_pid = make_peer_id(rhash, me["id"])
    vc_join(gid, me["id"], vc["id"], my_pid)
    st.session_state["in_vc_gid"] = gid

    vh1, vh2 = st.columns([4.2, 1.4], vertical_alignment="center")
    with vh1:
        render_html(f"""
        <div class="channel-bar" style="margin-bottom:0;">
          <div class="channel-title">
            <span class="channel-hash">🔊</span>
            <h2>{html.escape(vc['name'])}</h2>
            <span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])} · Bas-Konuş & HD Ses</span>
          </div>
          <span class="pill pill-live">● Canlı Ses Stüdyosu</span>
        </div>
        """)
    with vh2:
        bc1, bc2 = st.columns(2)
        if bc1.button("💬 Sohbete Dön", use_container_width=True):
            st.session_state["page"] = "chat"
            rr()
        if bc2.button("🚪 Odadan Çık", use_container_width=True):
            q("DELETE FROM voice_presence WHERE gid=? AND uid=?", (gid, me["id"]), w=True)
            st.session_state.pop("in_vc_gid", None)
            st.session_state["page"] = "home"
            rr()

    st.caption("💡 Başka sayfaya geçersen gömülü ses penceresi kapanır. Sohbet ederken sesin kesilmesin istiyorsan **↗️ Ayrı Pencerede Aç**'ı kullan.")

    all_mems = q("SELECT u.id, u.name FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.id", (gid,))
    all_member_peers = [
        {"uid": r["id"], "name": r["name"], "color": ucolor(r["id"]), "peerId": make_peer_id(rhash, r["id"])}
        for r in all_mems
    ]

    voice_cfg = {
        "roomHash": rhash,
        "channelName": vc["name"],
        "groupName": G["name"],
        "myUid": me["id"],
        "myName": me["name"],
        "myColor": ucolor(me["id"]),
        "myPeerId": my_pid,
        "allMemberPeers": all_member_peers,
        "iceServers": turn_ice_servers(),
    }

    theme_accent = THEMES.get(active_theme_key, THEMES["aurora"])["accent"]
    components.html(build_voice_studio_html(voice_cfg, theme_accent), height=730, scrolling=True)

    if is_owner and len(vcs) > 1:
        with st.expander("⚙️ Bu Ses Kanalını Yönet"):
            st.caption(f"Kanal: **{vc['name']}**")
            if st.button("🗑 Bu Ses Kanalını Sil", key=f"del_vc_{vc['id']}"):
                q("DELETE FROM voice_presence WHERE vc_id=?", (vc["id"],), w=True)
                q("DELETE FROM voice_channels WHERE id=? AND gid=?", (vc["id"], gid), w=True)
                st.session_state.pop("in_vc_gid", None)
                st.session_state["page"] = "home"
                st.session_state.pop("active_vc_id", None)
                rr()

# =====================================================================
# 3. GÖREVLER (KANBAN)
# =====================================================================
elif page == "tasks":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">📋</span><h2>Görevler</h2><span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span></div>
      <span class="pill">Kanban Panosu</span>
    </div>
    """)
    all_t = q("SELECT status FROM tasks WHERE gid=?", (gid,))
    done_c = sum(1 for x in all_t if x["status"] == "done")
    render_html(f"""
    <div class="kpi-grid">
      <div class="kpi-box"><div class="kpi-title">Toplam Görev</div><div class="kpi-num">{len(all_t)}</div></div>
      <div class="kpi-box"><div class="kpi-title">Açık Görev</div><div class="kpi-num">{len(all_t) - done_c}</div></div>
      <div class="kpi-box"><div class="kpi-title">Tamamlanan</div><div class="kpi-num">{done_c}</div></div>
      <div class="kpi-box"><div class="kpi-title">Tamamlanma</div><div class="kpi-num">%{int(done_c * 100 / len(all_t)) if all_t else 0}</div></div>
    </div>
    """)
    if all_t:
        st.progress(done_c / len(all_t))

    mem = [r["uid"] for r in q("SELECT uid FROM members WHERE gid=?", (gid,))]
    mem_names = {r["id"]: r["name"] for r in q(
        "SELECT u.id, u.name FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=?", (gid,)
    )}
    PRIOS = {"high": ("Yüksek", "tag-high"), "mid": ("Orta", "tag-mid"), "low": ("Düşük", "tag-low")}
    COLS = [("todo", "📋 Yapılacak"), ("doing", "🔨 Sürüyor"), ("done", "✅ Bitti")]

    with st.container(border=True):
        with st.form("nt", clear_on_submit=True):
            c = st.columns([3.2, 1.5, 1.5, 1.3, 1])
            ti = c[0].text_input("Görev", placeholder="Yeni görev başlığı…", label_visibility="collapsed", max_chars=200)
            du = c[1].date_input("Tarih", value=None, label_visibility="collapsed")
            wh = c[2].selectbox("Kişi", [None] + mem, format_func=lambda i: "Atanmadı" if i is None else mem_names.get(i, uname(i)), label_visibility="collapsed")
            pr = c[3].selectbox("Öncelik", ["mid", "high", "low"], format_func=lambda k: PRIOS[k][0], label_visibility="collapsed")
            if c[4].form_submit_button("Ekle", type="primary", use_container_width=True) and ti.strip():
                q(
                    "INSERT INTO tasks(gid,title,due,assignee,uid,ts,priority) VALUES(?,?,?,?,?,?,?)",
                    (gid, ti.strip(), du.isoformat() if du else "", wh, me["id"], time.time(), pr),
                    w=True,
                )
                rr()

    cols = st.columns(3)
    today_iso = today_tr().isoformat()
    for i, (k, lab) in enumerate(COLS):
        ts = q("SELECT * FROM tasks WHERE gid=? AND status=? ORDER BY due='', due", (gid, k))
        with cols[i]:
            st.markdown(f"#### {lab} ({len(ts)})")
            if not ts:
                st.caption("Boş")
            for t in ts:
                p_key = t["priority"] if t["priority"] in PRIOS else "mid"
                p_lbl, p_cls = PRIOS[p_key]
                with st.container(border=True):
                    render_html(
                        f"<div style='display:flex; justify-content:space-between; align-items:flex-start; gap:8px; margin-bottom:6px;'>"
                        f"<strong style='font-size:0.93rem;'>{html.escape(t['title'])}</strong>"
                        f"<span class='{p_cls}'>{p_lbl}</span>"
                        f"</div>"
                    )
                    meta = []
                    if t["due"]:
                        meta.append(("🔴 " if t["due"] < today_iso and k != "done" else "📅 ") + t["due"])
                    if t["assignee"]:
                        meta.append("👤 " + mem_names.get(t["assignee"], uname(t["assignee"])))
                    if meta:
                        st.caption(" · ".join(meta))
                    b = st.columns(3)
                    if i > 0 and b[0].button("←", key=f"tl_{t['id']}", use_container_width=True):
                        q("UPDATE tasks SET status=? WHERE id=? AND gid=?", (COLS[i - 1][0], t["id"], gid), w=True)
                        rr()
                    if i < 2 and b[1].button("→", key=f"tr_{t['id']}", use_container_width=True):
                        q("UPDATE tasks SET status=? WHERE id=? AND gid=?", (COLS[i + 1][0], t["id"], gid), w=True)
                        rr()
                    if b[2].button("🗑", key=f"td_{t['id']}", use_container_width=True):
                        q("DELETE FROM tasks WHERE id=? AND gid=?", (t["id"], gid), w=True)
                        rr()

# =====================================================================
# 4. ANKETLER
# =====================================================================
elif page == "polls":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">📊</span><h2>Anketler</h2><span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span></div>
      <span class="pill">Oylama</span>
    </div>
    """)
    with st.expander("➕ Yeni Anket Oluştur", expanded=False):
        with st.form("np", clear_on_submit=True):
            pq = st.text_input("Anket Sorusu", placeholder="Örn: Toplantı saat kaçta olsun?", max_chars=200)
            po = st.text_area("Seçenekler (her satıra bir seçenek)", placeholder="19:00\n20:30\n21:00", height=110)
            if st.form_submit_button("Anketi Başlat", type="primary"):
                opts = [x.strip()[:120] for x in po.splitlines() if x.strip()][:12]
                if pq.strip() and len(opts) >= 2:
                    pid = q("INSERT INTO polls(gid,question,uid,ts) VALUES(?,?,?,?)", (gid, pq.strip(), me["id"], time.time()), w=True)
                    for o in opts:
                        q("INSERT INTO poll_options(pid,text) VALUES(?,?)", (pid, o), w=True)
                    rr()
                else:
                    st.error("Bir soru ve en az 2 seçenek girmelisin.")

    polls = q("SELECT * FROM polls WHERE gid=? ORDER BY id DESC", (gid,))
    if not polls:
        st.info("Henüz anket yok. Yukarıdan yeni bir anket oluşturabilirsin.")
    for p in polls:
        with st.container(border=True):
            pc1, pc2 = st.columns([6, 1])
            pc1.markdown(f"<h3 style='margin:0 0 4px;'>{html.escape(p['question'])}</h3>", unsafe_allow_html=True)
            pc1.caption(f"Oluşturan: {uname(p['uid'])} · {fmt_dt(p['ts'])}")
            if (p["uid"] == me["id"] or is_owner) and pc2.button("🗑 Sil", key=f"dp_{p['id']}", use_container_width=True):
                q("DELETE FROM poll_votes WHERE pid=?", (p["id"],), w=True)
                q("DELETE FROM poll_options WHERE pid=?", (p["id"],), w=True)
                q("DELETE FROM polls WHERE id=? AND gid=?", (p["id"], gid), w=True)
                rr()

            opts = q("SELECT * FROM poll_options WHERE pid=?", (p["id"],))
            votes = q("SELECT * FROM poll_votes WHERE pid=?", (p["id"],))
            my_v = next((v["oid"] for v in votes if v["uid"] == me["id"]), None)
            total_v = len(votes)

            for o in opts:
                oc = sum(1 for v in votes if v["oid"] == o["id"])
                pct = int(oc * 100 / total_v) if total_v else 0
                cb, cp = st.columns([2.5, 4.5])
                lbl = f"✅ {o['text']}" if my_v == o["id"] else o["text"]
                if cb.button(lbl, key=f"vo_{o['id']}", use_container_width=True, type="primary" if my_v == o["id"] else "secondary"):
                    q("INSERT OR REPLACE INTO poll_votes(pid,uid,oid) VALUES(?,?,?)", (p["id"], me["id"], o["id"]), w=True)
                    rr()
                cp.progress(pct / 100, text=f"{oc} oy (%{pct})")
            st.caption(f"Toplam oy: {total_v}")

# =====================================================================
# 5. NOTLAR
# =====================================================================
elif page == "notes":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">📝</span><h2>Notlar</h2><span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span></div>
      <span class="pill">Markdown</span>
    </div>
    """)
    notes = q("SELECT * FROM notes WHERE gid=? ORDER BY ts DESC", (gid,))
    L, R = st.columns([1.2, 3])
    sk = f"note_{gid}"

    def _forget_note_state(nid):
        for kk in (f"nti_{nid}", f"nbo_{nid}", f"nts_{nid}"):
            st.session_state.pop(kk, None)

    with L:
        if st.button("➕ Yeni Not", use_container_width=True, type="primary"):
            st.session_state[sk] = q(
                "INSERT INTO notes(gid,title,body,uid,ts) VALUES(?,?,?,?,?)",
                (gid, "Yeni Not", "", me["id"], time.time()),
                w=True,
            )
            rr()
        st.write("")
        for n in notes:
            if st.button(
                "📄 " + (n["title"] or "Adsız")[:40],
                key=f"nb_{n['id']}",
                use_container_width=True,
                type="primary" if st.session_state.get(sk) == n["id"] else "secondary",
            ):
                _forget_note_state(n["id"])
                st.session_state[sk] = n["id"]
                rr()
    with R:
        n = q("SELECT * FROM notes WHERE id=? AND gid=?", (st.session_state.get(sk), gid), one=True)
        if not n:
            st.info("Soldan bir not seç veya yeni oluştur.")
        else:
            nmode = st.radio("Görünüm", ["✏️ Düzenle", "👁️ Önizle"], horizontal=True, label_visibility="collapsed", key=f"nm_{n['id']}")
            if nmode == "👁️ Önizle":
                with st.container(border=True):
                    render_html(f"<h2 style='margin:0 0 8px;'>{html.escape(n['title'] or 'Adsız')}</h2>")
                    st.markdown(n["body"] or "*Henüz içerik eklenmemiş.*")
            else:
                ts_key = f"nts_{n['id']}"
                if ts_key not in st.session_state:
                    st.session_state[ts_key] = n["ts"]
                with st.form(f"nf_{n['id']}"):
                    ti = st.text_input("Başlık", n["title"], key=f"nti_{n['id']}", max_chars=120)
                    bo = st.text_area("İçerik (Markdown destekler)", n["body"], height=360, key=f"nbo_{n['id']}")
                    c1, c2 = st.columns(2)
                    if c1.form_submit_button("💾 Kaydet", type="primary", use_container_width=True):
                        if n["ts"] != st.session_state[ts_key] and n["uid"] != me["id"]:
                            st.session_state[ts_key] = n["ts"]
                            st.warning(
                                f"⚠️ Bu notu bu arada **{uname(n['uid'])}** değiştirdi ({fmt_dt(n['ts'])}). "
                                "Tekrar **Kaydet**'e basarsan onun değişikliklerinin üzerine yazılır."
                            )
                        else:
                            now_ts = time.time()
                            q("UPDATE notes SET title=?,body=?,uid=?,ts=? WHERE id=? AND gid=?", (ti.strip() or "Adsız", bo, me["id"], now_ts, n["id"], gid), w=True)
                            st.session_state[ts_key] = now_ts
                            st.toast("Not kaydedildi!")
                            rr()
                    if c2.form_submit_button("🗑 Sil", use_container_width=True):
                        q("DELETE FROM notes WHERE id=? AND gid=?", (n["id"], gid), w=True)
                        _forget_note_state(n["id"])
                        st.session_state.pop(sk, None)
                        rr()
            st.caption(f"Son düzenleyen: {uname(n['uid'])} · {fmt_dt(n['ts'])}")

# =====================================================================
# 6. DOSYALAR
# =====================================================================
elif page == "files":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">📁</span><h2>Dosyalar</h2><span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span></div>
      <span class="pill">Ortak Depo</span>
    </div>
    """)
    used_mb = group_usage_bytes(gid) / 1048576
    uk = f"uk_{gid}_{st.session_state.get('upn', 0)}"
    with st.container(border=True):
        up = st.file_uploader("Dosya yükle", accept_multiple_files=True, key=uk)
        st.caption(f"Dosya başına en fazla {MAX_UPLOAD_MB} MB · Grup kotası: {used_mb:.1f} / {GROUP_QUOTA_MB} MB")
        if up and st.button("⬆ Seçilenleri Yükle", type="primary"):
            errs, ok = [], 0
            for f in up:
                err = upload_error(gid, f.name, f.size)
                if err:
                    errs.append(f"**{f.name}**: {err}")
                else:
                    save_uploaded_file(gid, me["id"], f)
                    ok += 1
            for e_ in errs:
                st.error(e_)
            if ok:
                st.session_state["upn"] = st.session_state.get("upn", 0) + 1
                st.toast(f"{ok} dosya yüklendi!")
                if not errs:
                    rr()

    files = q("SELECT * FROM files WHERE gid=? ORDER BY ts DESC", (gid,))
    f_uids = list({f["uid"] for f in files})
    f_names = {r["id"]: r["name"] for r in q(
        "SELECT id, name FROM users WHERE id IN (%s)" % ",".join("?" * len(f_uids)), tuple(f_uids)
    )} if f_uids else {}
    if not files:
        st.info("Henüz yüklenmiş dosya yok.")
    for f in files:
        p = UP / f["path"]
        ext = Path(f["name"]).suffix.lower()
        with st.container(border=True):
            c = st.columns([4.5, 1.5, 1.3, 1], vertical_alignment="center")
            with c[0]:
                render_html(
                    f"<div>📄 <strong>{html.escape(f['name'])}</strong>"
                    f"<div style='font-size:0.78rem; color:#94a3b8;'>{html.escape(f_names.get(f['uid'], 'Bilinmeyen'))} · {fmt_dt(f['ts'])}</div></div>"
                )
            sz = f"{f['size'] / 1048576:.1f} MB" if f["size"] > 1048576 else f"{max(1, f['size'] // 1024)} KB"
            c[1].caption(sz)
            dl_key = f"dlr_{f['id']}"
            if p.exists():
                if st.session_state.get(dl_key):
                    c[2].download_button("⬇ İndir", data=p.read_bytes(), file_name=f["name"], key=f"dl_{f['id']}", use_container_width=True)
                elif c[2].button("⬇ Hazırla", key=f"dlb_{f['id']}", use_container_width=True):
                    st.session_state[dl_key] = True
                    rr()
            if (f["uid"] == me["id"] or is_owner) and c[3].button("🗑", key=f"fd_{f['id']}", use_container_width=True):
                p.unlink(missing_ok=True)
                q("DELETE FROM files WHERE id=? AND gid=?", (f["id"], gid), w=True)
                st.session_state.pop(dl_key, None)
                rr()
            if p.exists() and ext in IMG_EXTS:
                st.image(str(p), width=320)
            elif p.exists() and ext in AUDIO_EXTS:
                st.audio(str(p))

# =====================================================================
# 7. ÜYELER, DAVET & AYARLAR
# =====================================================================
elif page == "members":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">👥</span><h2>Üyeler & Davet</h2><span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span></div>
      <span class="pill">👥 {cnt_mem} Üye</span>
    </div>
    """)
    with st.container(border=True):
        st.markdown("#### 🔗 Arkadaşlarını Davet Et")
        st.caption("Sağ üstteki kopyala simgesine basıp linki direkt WhatsApp veya Discord'dan atabilirsin:")
        st.code(invite_link(G["code"]), language=None)
        ci1, ci2 = st.columns([4, 1.5], vertical_alignment="center")
        ci1.caption(f"Alternatif grup kodu: **{G['code']}**")
        if is_owner and ci2.button("🔄 Kodu Yenile", use_container_width=True):
            q("UPDATE groups SET code=? WHERE id=?", (new_group_code(), gid), w=True)
            st.toast("Davet linki yenilendi!")
            rr()

    st.markdown(f"#### 👥 Grup Üyeleri ({cnt_mem})")
    now_ts = time.time()
    members = q(
        """SELECT u.id, u.name, u.last_seen, u.status_text,
             (SELECT COUNT(*) FROM messages WHERE gid=m.gid AND uid=u.id)
           + (SELECT COUNT(*) FROM tasks    WHERE gid=m.gid AND uid=u.id)
           + (SELECT COUNT(*) FROM notes    WHERE gid=m.gid AND uid=u.id)
           + (SELECT COUNT(*) FROM files    WHERE gid=m.gid AND uid=u.id) AS contrib
           FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name""",
        (gid,),
    )
    for r in members:
        contrib = r["contrib"]
        is_on = (now_ts - (r["last_seen"] or 0)) <= 120
        dot_cls = "dot-on" if is_on else "dot-off"
        seen_txt = "Çevrimiçi" if is_on else (f"Son görülme: {fmt_dt(r['last_seen'])}" if r["last_seen"] else "Çevrimdışı")
        with st.container(border=True):
            c1, c2 = st.columns([6, 1.2], vertical_alignment="center")
            role_tag = "👑 Kurucu" if r["id"] == G["owner"] else "Üye"
            col = ucolor(r["id"])
            init_ch = html.escape(r["name"][0].upper())
            with c1:
                render_html(
                    f"<div style='display:flex; align-items:center; gap:10px;'>"
                    f"<div class='avatar-wrap'><div class='avatar-circle' style='background:{col};'>{init_ch}</div><span class='{dot_cls}'></span></div>"
                    f"<div><strong>{html.escape(r['name'])}</strong> <span style='color:#94a3b8; font-size:0.8rem;'>· {role_tag}</span>"
                    f"<div style='font-size:0.76rem; color:#94a3b8;'>{seen_txt} · {contrib} katkı</div></div></div>"
                )
            if is_owner and r["id"] != me["id"] and c2.button("Çıkar", key=f"kick_{r['id']}", use_container_width=True):
                q("DELETE FROM voice_presence WHERE gid=? AND uid=?", (gid, r["id"]), w=True)
                q("DELETE FROM members WHERE gid=? AND uid=?", (gid, r["id"]), w=True)
                rr()

    st.markdown("#### ⚙️ Grup Ayarları")
    with st.container(border=True):
        if is_owner:
            with st.form("g_settings"):
                gs1, gs2 = st.columns([4, 1.2])
                new_name = gs1.text_input("Grup Adı", value=G["name"], max_chars=60)
                cur_ico_idx = GROUP_ICONS.index(g_icon) if g_icon in GROUP_ICONS else 0
                new_icon = gs2.selectbox("Sunucu İkonu", GROUP_ICONS, index=cur_ico_idx)
                new_notice = st.text_input("Sabit Grup Duyurusu (boş bırakırsan gizlenir)", value=G["notice"] or "", max_chars=300)
                if st.form_submit_button("Ayarları Kaydet", type="primary"):
                    if new_name.strip():
                        q("UPDATE groups SET name=?, notice=?, icon=? WHERE id=?", (new_name.strip(), new_notice.strip(), new_icon, gid), w=True)
                        st.toast("Ayarlar kaydedildi!")
                        rr()

            if me["name"].lower() in ADMIN_USERS and DB.exists():
                st.divider()
                st.caption("🛡️ Yönetici: tam veritabanı yedeği (tüm gruplar ve kullanıcılar). Güvenli sakla, kimseyle paylaşma.")
                if st.button("💾 Yedeği Hazırla"):
                    tmp = BK / f"export-{secrets.token_hex(4)}.db"
                    backup_db(tmp)
                    st.session_state["admin_export"] = (tmp.read_bytes(), f"ekip-yedek-{today_tr().isoformat()}.db")
                    tmp.unlink(missing_ok=True)
                if st.session_state.get("admin_export"):
                    data_b, fname_b = st.session_state["admin_export"]
                    st.download_button("⬇ Yedeği İndir (.db)", data=data_b, file_name=fname_b, mime="application/octet-stream")

            st.divider()
            with st.expander("⚠️ Tehlikeli Bölge: Grubu Sil"):
                st.warning("Bu işlem grubu ve içindeki tüm sohbet, ses kanalı, görev, not ve dosyaları kalıcı olarak siler.")
                if st.button("Grubu Kalıcı Olarak Sil", type="primary"):
                    delete_group(gid)
                    st.session_state.pop("in_vc_gid", None)
                    st.session_state["page"] = "home"
                    st.query_params.pop("g", None)
                    rr()
        else:
            if st.button("🚪 Gruptan Ayrıl"):
                q("DELETE FROM voice_presence WHERE gid=? AND uid=?", (gid, me["id"]), w=True)
                q("DELETE FROM members WHERE gid=? AND uid=?", (gid, me["id"]), w=True)
                st.session_state.pop("in_vc_gid", None)
                st.session_state["page"] = "home"
                st.query_params.pop("g", None)
                rr()

# =====================================================================
# 8. NASIL KULLANILIR / HIZLI REHBER
# =====================================================================
elif page == "guide":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">❓</span><h2>Nasıl Kullanılır?</h2><span class="channel-sub">{html.escape(g_icon + ' ' + G['name'])}</span></div>
      <span class="pill">Hızlı Başlangıç Rehberi</span>
    </div>
    <div class="hero-box">
      <div class="hero-badge">📖 KULLANIM KILAVUZU & İPUÇLARI</div>
      <h2 class="hero-title">Ekip Alanı'ndan En İyi Şekilde Yararlan</h2>
      <p class="hero-desc">
        Uygulamaya ilk defa girdiysen aşağıdaki 3 adımı ve kanal özetlerini inceleyerek ekibinle hemen çalışmaya başlayabilirsin.
      </p>
    </div>
    """)
    render_guide_content()
    st.write("")
    gc1, gc2 = st.columns(2)
    if gc1.button("🏠 Genel Karşılama Ekranına Dön", type="primary", use_container_width=True):
        st.session_state["page"] = "home"
        rr()
    if gc2.button("💬 Sohbet Kanalına Git", use_container_width=True):
        st.session_state["page"] = "chat"
        rr()
