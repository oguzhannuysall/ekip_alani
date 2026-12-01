"""Ekip Çalışma Alanı v5 - Discord/WhatsApp Web Arayüzü, TR Saati (UTC+3), Canlı Üyeler, Alıntı, Sohbet İçi Dosya."""
import base64, hashlib, hmac, html, os, re, secrets, shutil, sqlite3, time, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
import streamlit as st

DATA = Path(os.environ.get("DATA_DIR", "data"))
UP = DATA / "uploads"
BK = DATA / "backups"
for d in (DATA, UP, BK):
    d.mkdir(parents=True, exist_ok=True)
DB = DATA / "ekip2.db"
TR_TZ = timezone(timedelta(hours=3))

st.set_page_config(page_title="Ekip Alanı", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")

def render_html(markup: str):
    clean = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)

# ---------- Hareketli Arka Plan + Discord / WhatsApp Web CSS ----------
render_html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
  --bg-sidebar: rgba(17, 19, 26, 0.94);
  --bg-surface: rgba(24, 27, 36, 0.84);
  --bg-card: rgba(30, 34, 46, 0.88);
  --bg-hover: rgba(48, 54, 72, 0.72);
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.14);
  --text-main: #f1f5f9;
  --text-muted: #94a3b8;
  --accent: #5865f2;
  --accent-hover: #4752c4;
  --wp-mine: #0b4f4a;
  --wp-mine-border: #116e66;
  --wp-other: #1e2330;
}

@keyframes auroraFlow {
  0%   { background-position: 0% 50%; }
  50%  { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}

html, body, [class*="css"] {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  color: var(--text-main);
}

.stApp, [data-testid="stAppViewContainer"] {
  background: linear-gradient(125deg, #090c12 0%, #10172a 24%, #0b1c24 50%, #17122b 76%, #090c12 100%) !important;
  background-size: 320% 320% !important;
  animation: auroraFlow 22s ease-in-out infinite !important;
  color: var(--text-main) !important;
}

[data-testid="stHeader"] {
  background: rgba(9, 12, 18, 0.55) !important;
  backdrop-filter: blur(12px);
}

.block-container {
  padding-top: 1.1rem !important;
  padding-bottom: 1.5rem !important;
  max-width: 1360px;
}

/* Discord Tarzı Sol Menü */
[data-testid="stSidebar"] {
  background: var(--bg-sidebar) !important;
  backdrop-filter: blur(16px);
  border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] * {
  color: var(--text-main);
}
[data-testid="stSidebar"] .stButton > button {
  justify-content: flex-start !important;
  padding: 0.48rem 0.85rem !important;
  background: transparent !important;
  border: 1px solid transparent !important;
  color: #cbd5e1 !important;
  font-size: 0.9rem !important;
  font-weight: 500 !important;
  border-radius: 8px !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(255, 255, 255, 0.06) !important;
  color: #ffffff !important;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  background: rgba(88, 101, 242, 0.22) !important;
  border-left: 3px solid var(--accent) !important;
  color: #ffffff !important;
  font-weight: 600 !important;
}

/* Input & Select */
input, textarea, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea,
[data-baseweb="select"] > div {
  background-color: rgba(15, 18, 26, 0.9) !important;
  color: var(--text-main) !important;
  border-color: var(--border-strong) !important;
  border-radius: 10px !important;
}
input::placeholder, textarea::placeholder {
  color: #64748b !important;
}
label, .stTextInput label, .stSelectbox label, .stTextArea label, .stDateInput label {
  color: var(--text-muted) !important;
  font-size: 0.82rem !important;
}

/* Genel Butonlar */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] > button {
  border-radius: 9px !important;
  font-weight: 500 !important;
  border: 1px solid var(--border-strong) !important;
  background-color: var(--bg-card) !important;
  color: var(--text-main) !important;
  transition: all 0.15s ease !important;
}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover, [data-testid="stPopover"] > button:hover {
  background-color: var(--bg-hover) !important;
  border-color: rgba(255, 255, 255, 0.22) !important;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background-color: var(--accent) !important;
  border-color: var(--accent) !important;
  color: #ffffff !important;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
  background-color: var(--accent-hover) !important;
}

/* Kartlar & Konteynerler */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--bg-surface) !important;
  backdrop-filter: blur(12px);
  border: 1px solid var(--border) !important;
  border-radius: 14px !important;
}
[data-testid="stExpander"] {
  background: var(--bg-card) !important;
  border: 1px solid var(--border) !important;
  border-radius: 10px !important;
}

/* Alt Chat Girişi */
[data-testid="stBottom"], [data-testid="stBottom"] > div {
  background: transparent !important;
}
[data-testid="stChatInput"] {
  background: rgba(22, 26, 36, 0.95) !important;
  backdrop-filter: blur(14px);
  border: 1px solid var(--border-strong) !important;
  border-radius: 14px !important;
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.35);
}
[data-testid="stChatInput"] textarea {
  color: var(--text-main) !important;
}

/* Üst Kanal Başlığı (Discord / WP Web Tarzı) */
.channel-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 18px;
  background: var(--bg-surface);
  backdrop-filter: blur(14px);
  border: 1px solid var(--border);
  border-radius: 13px;
  margin-bottom: 10px;
}
.channel-title {
  display: flex;
  align-items: center;
  gap: 10px;
}
.channel-hash {
  color: #64748b;
  font-size: 1.35rem;
  font-weight: 700;
}
.channel-bar h2 {
  margin: 0;
  font-size: 1.12rem;
  font-weight: 700;
  color: var(--text-main);
}
.channel-sub {
  font-size: 0.8rem;
  color: var(--text-muted);
  margin-left: 8px;
  padding-left: 10px;
  border-left: 1px solid var(--border-strong);
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: rgba(88, 101, 242, 0.16);
  color: #c7d2fe;
  border: 1px solid rgba(88, 101, 242, 0.35);
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
}

/* Duyuru & Yanıtlama Çubukları */
.notice-bar {
  background: rgba(245, 158, 11, 0.11);
  border: 1px solid rgba(245, 158, 11, 0.28);
  color: #fde68a;
  padding: 8px 14px;
  border-radius: 10px;
  font-size: 0.84rem;
  margin-bottom: 10px;
}
.reply-banner {
  background: rgba(88, 101, 242, 0.14);
  border-left: 3px solid var(--accent);
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 0.83rem;
  color: #e2e8f0;
}

/* Sidebar Alt Kullanıcı Kartı */
.user-panel {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 11px;
  background: rgba(11, 13, 19, 0.85);
  border: 1px solid var(--border);
  border-radius: 11px;
  margin-top: 6px;
  margin-bottom: 8px;
}
.avatar-wrap {
  position: relative;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
}
.avatar-circle {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.86rem;
  color: #090c12;
}
.dot-on, .dot-off {
  position: absolute;
  bottom: -1px;
  right: -1px;
  width: 11px;
  height: 11px;
  border-radius: 50%;
  border: 2px solid #11131a;
}
.dot-on  { background: #22c55e; }
.dot-off { background: #64748b; }

/* Sohbet Alanı & WhatsApp Web + Discord Baloncukları */
.chat-canvas {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 6px;
  background-image: radial-gradient(rgba(255, 255, 255, 0.045) 1px, transparent 1px);
  background-size: 22px 22px;
  border-radius: 10px;
  min-height: 440px;
}
.date-sep {
  display: flex;
  justify-content: center;
  margin: 8px 0;
}
.date-sep span {
  background: rgba(15, 19, 28, 0.9);
  border: 1px solid var(--border);
  color: #94a3b8;
  font-size: 0.72rem;
  font-weight: 600;
  padding: 3px 12px;
  border-radius: 999px;
}
.msg-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  width: 100%;
}
.msg-row.mine  { justify-content: flex-end; }
.msg-row.other { justify-content: flex-start; }
.msg-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.8rem;
  color: #090c12;
  flex-shrink: 0;
  margin-bottom: 2px;
}
.msg-bubble {
  max-width: 74%;
  min-width: 135px;
  padding: 8px 12px 6px 12px;
  border-radius: 14px;
  word-wrap: break-word;
  overflow-wrap: break-word;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.22);
}
.msg-bubble.mine {
  background: var(--wp-mine);
  border: 1px solid var(--wp-mine-border);
  border-bottom-right-radius: 3px;
}
.msg-bubble.other {
  background: var(--wp-other);
  border: 1px solid var(--border-strong);
  border-bottom-left-radius: 3px;
}
.msg-author {
  font-size: 0.77rem;
  font-weight: 700;
  margin-bottom: 3px;
  line-height: 1.2;
}
.msg-quote {
  background: rgba(0, 0, 0, 0.24);
  border-left: 3px solid #818cf8;
  border-radius: 6px;
  padding: 4px 8px;
  margin-bottom: 6px;
  font-size: 0.78rem;
  color: #cbd5e1;
}
.msg-body {
  font-size: 0.92rem;
  line-height: 1.46;
  color: #f8fafc;
}
.msg-body a {
  color: #60a5fa;
  text-decoration: underline;
}
.mention {
  background: rgba(88, 101, 242, 0.28);
  color: #c7d2fe;
  padding: 1px 5px;
  border-radius: 5px;
  font-weight: 600;
}
.chat-img {
  max-width: 280px;
  max-height: 240px;
  border-radius: 9px;
  margin-top: 6px;
  display: block;
  border: 1px solid rgba(255, 255, 255, 0.1);
}
.chat-file-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  padding: 5px 10px;
  background: rgba(0, 0, 0, 0.28);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 8px;
  font-size: 0.8rem;
  color: #e2e8f0;
}
.msg-foot {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 4px;
  font-size: 0.68rem;
  color: rgba(241, 245, 249, 0.6);
  margin-top: 4px;
}
.ticks { color: #38bdf8; font-weight: 700; letter-spacing: -2px; margin-right: 2px; }

/* Sağ Üye Paneli (Discord Tarzı) */
.m-sec {
  font-size: 0.7rem;
  font-weight: 700;
  color: #64748b;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  margin: 10px 0 6px;
}
.m-row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 6px 8px;
  border-radius: 8px;
  transition: background 0.15s;
}
.m-row:hover { background: rgba(255, 255, 255, 0.05); }
.m-name { font-size: 0.85rem; font-weight: 600; color: #e2e8f0; line-height: 1.2; }
.m-sub  { font-size: 0.72rem; color: #94a3b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 145px; }

/* Görev Etiketleri & KPI */
.tag-high { background: rgba(239,68,68,.18); color: #fca5a5; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 600; }
.tag-mid  { background: rgba(245,158,11,.18); color: #fcd34d; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 600; }
.tag-low  { background: rgba(16,185,129,.18); color: #6ee7b7; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 600; }
.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
.kpi-box  { background: var(--bg-surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }
.kpi-title { font-size: 0.74rem; color: var(--text-muted); font-weight: 500; }
.kpi-num   { font-size: 1.35rem; font-weight: 700; color: var(--text-main); margin-top: 2px; }

@media (max-width: 768px) {
  .kpi-grid { grid-template-columns: repeat(2, 1fr); }
  .msg-bubble { max-width: 88%; }
  .channel-sub { display: none; }
}
</style>
""")

# ---------- Veritabanı ----------
def conn():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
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

@st.cache_resource
def init_db_v5():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, pw TEXT, salt TEXT,
        created REAL, last_seen REAL DEFAULT 0, status_text TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid INTEGER, expires REAL);
    CREATE TABLE IF NOT EXISTS groups(
        id INTEGER PRIMARY KEY, name TEXT, code TEXT UNIQUE, owner INTEGER,
        created REAL, notice TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS members(gid INTEGER, uid INTEGER, PRIMARY KEY(gid, uid));
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY, gid INTEGER, uid INTEGER, text TEXT, ts REAL,
        reply_to INTEGER DEFAULT NULL, file_id INTEGER DEFAULT NULL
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
    """)
    migrations = (
        "ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'mid'",
        "ALTER TABLE groups ADD COLUMN notice TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN last_seen REAL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN status_text TEXT DEFAULT ''",
        "ALTER TABLE messages ADD COLUMN reply_to INTEGER DEFAULT NULL",
        "ALTER TABLE messages ADD COLUMN file_id INTEGER DEFAULT NULL",
    )
    for sql in migrations:
        try:
            c.execute(sql)
        except sqlite3.OperationalError:
            pass
    c.commit()
    c.close()

    day = BK / f"ekip-{today_tr().isoformat()}.db"
    if DB.exists() and not day.exists():
        shutil.copy2(DB, day)
        for old in sorted(BK.glob("ekip-*.db"))[:-7]:
            old.unlink(missing_ok=True)
    return True

init_db_v5()

# ---------- Yardımcı Fonksiyonlar (TR Saat Dilimi + Biçimlendirme) ----------
PALETTE = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#2dd4bf", "#818cf8"]
URL_RE = re.compile(r"(https?://[^\s<>\"']+)")
MENTION_RE = re.compile(r"(?<!\w)(@[A-Za-z0-9_çğıöşüÇĞİÖŞÜ]{2,24})")
IMG_EXTS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}

def ucolor(uid): return PALETTE[int(uid) % len(PALETTE)]
def hp(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()

def fmt_dt(ts): return datetime.fromtimestamp(ts, TR_TZ).strftime("%d.%m %H:%M")
def fmt_hm(ts): return datetime.fromtimestamp(ts, TR_TZ).strftime("%H:%M")

def day_label(ts):
    d = datetime.fromtimestamp(ts, TR_TZ).date()
    t = today_tr()
    if d == t:
        return "Bugün"
    if d == t - timedelta(days=1):
        return "Dün"
    return d.strftime("%d.%m.%Y")

def format_chat_text(raw: str) -> str:
    """Linkleri tıklanabilir yapar, @etiketleri vurgular, XSS'e karşı güvenli."""
    parts = URL_RE.split(raw)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            safe_url = html.escape(part, quote=True)
            out.append(f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_url}</a>')
        else:
            escaped = html.escape(part)
            escaped = MENTION_RE.sub(r'<span class="mention">\1</span>', escaped)
            out.append(escaped.replace("\n", "<br>"))
    return "".join(out)

def qp_int(key, default=0):
    try:
        return int(st.query_params.get(key, default) or default)
    except (ValueError, TypeError):
        return default

def register(n, p):
    n = n.strip()
    if len(n) < 2 or len(p) < 6:
        return "Kullanıcı adı en az 2, şifre en az 6 karakter olmalı."
    if q("SELECT 1 FROM users WHERE name=?", (n,), one=True):
        return "Bu kullanıcı adı zaten alınmış."
    s = secrets.token_hex(16)
    q("INSERT INTO users(name,pw,salt,created,last_seen) VALUES(?,?,?,?,?)", (n, hp(p, s), s, time.time(), time.time()), w=True)
    return None

def login(n, p):
    u = q("SELECT * FROM users WHERE name=?", (n.strip(),), one=True)
    if not u or not hmac.compare_digest(u["pw"], hp(p, u["salt"])):
        return None
    t = secrets.token_urlsafe(24)
    q("INSERT INTO sessions VALUES(?,?,?)", (t, u["id"], time.time() + 30 * 86400), w=True)
    q("UPDATE users SET last_seen=? WHERE id=?", (time.time(), u["id"]), w=True)
    return u["id"], t

def me_():
    if "uid" not in st.session_state and (t := st.query_params.get("t")):
        s = q("SELECT * FROM sessions WHERE token=? AND expires>?", (t, time.time()), one=True)
        if s:
            st.session_state.update(uid=s["uid"], tok=t)
    return q("SELECT * FROM users WHERE id=?", (st.session_state["uid"],), one=True) if "uid" in st.session_state else None

def touch_seen(uid):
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

def save_uploaded_file(gid, uid, uf):
    sn = f"{uuid.uuid4().hex}_{Path(uf.name).name}"
    with open(UP / sn, "wb") as o:
        shutil.copyfileobj(uf, o, 1 << 20)
    return q(
        "INSERT INTO files(gid,name,path,size,uid,ts) VALUES(?,?,?,?,?,?)",
        (gid, uf.name, sn, uf.size, uid, time.time()),
        w=True,
    )

def img_data_uri(path: Path, ext: str):
    if ext not in IMG_EXTS or not path.exists() or path.stat().st_size > 2_000_000:
        return None
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{IMG_EXTS[ext]};base64,{b64}"

def rr():
    st.rerun()

# Davet kodunu giriş/kayıt boyunca sakla
if raw_inv := st.query_params.get("davet"):
    st.session_state["pending_invite"] = raw_inv.strip().upper()

# ---------- Giriş / Kayıt Ekranı ----------
me = me_()
if not me:
    _, mid, _ = st.columns([1, 1.35, 1])
    with mid:
        render_html("""
        <div style="text-align:center; padding: 36px 0 20px;">
          <div style="font-size:2.6rem;">⚡</div>
          <h1 style="margin:6px 0 4px; font-size:1.85rem; color:#f8fafc;">Ekip Alanı</h1>
          <p style="margin:0; color:#94a3b8; font-size:0.92rem;">Ekibinle sohbet et, görev planla, anket aç, dosya paylaş.</p>
        </div>
        """)
        if pinv := st.session_state.get("pending_invite"):
            g_inv = q("SELECT name FROM groups WHERE code=?", (pinv,), one=True)
            if g_inv:
                st.info(f"📩 **{g_inv['name']}** grubuna davet edildin! Katılmak için giriş yap veya hesap oluştur.")
        with st.container(border=True):
            mode = st.radio("İşlem", ["🔑 Giriş Yap", "✨ Kayıt Ol"], horizontal=True, label_visibility="collapsed")
            if mode == "🔑 Giriş Yap":
                with st.form("li"):
                    n = st.text_input("Kullanıcı adı", placeholder="ör. oguzhan")
                    p = st.text_input("Şifre", type="password", placeholder="••••••")
                    if st.form_submit_button("Giriş Yap", type="primary", use_container_width=True):
                        r = login(n, p)
                        if r:
                            st.session_state.update(uid=r[0], tok=r[1])
                            st.query_params["t"] = r[1]
                            rr()
                        else:
                            st.error("Kullanıcı adı veya şifre hatalı.")
            else:
                with st.form("re"):
                    n = st.text_input("Kullanıcı adı", key="rn", placeholder="En az 2 karakter")
                    p = st.text_input("Şifre", type="password", key="rp", placeholder="En az 6 karakter")
                    if st.form_submit_button("Hesap Oluştur", type="primary", use_container_width=True):
                        err = register(n, p)
                        if err:
                            st.error(err)
                        else:
                            r = login(n, p)
                            st.session_state.update(uid=r[0], tok=r[1])
                            st.query_params["t"] = r[1]
                            rr()
    st.stop()

touch_seen(me["id"])

# ---------- Bekleyen Davet Linkini İşle ----------
if pinv := st.session_state.pop("pending_invite", None):
    st.query_params.pop("davet", None)
    g_inv = q("SELECT * FROM groups WHERE code=?", (pinv,), one=True)
    if g_inv:
        q("INSERT OR IGNORE INTO members VALUES(?,?)", (g_inv["id"], me["id"]), w=True)
        st.query_params["g"] = str(g_inv["id"])
        st.toast(f"🎉 '{g_inv['name']}' grubuna katıldın!")
    else:
        st.toast("⚠️ Davet linki geçersiz veya yenilenmiş.")

# ---------- Discord Tarzı Sol Menü ----------
groups = q("SELECT g.* FROM groups g JOIN members m ON m.gid=g.id WHERE m.uid=? ORDER BY g.name", (me["id"],))
if "page" not in st.session_state:
    st.session_state["page"] = "chat"
if "show_members" not in st.session_state:
    st.session_state["show_members"] = True

with st.sidebar:
    ids = [g["id"] for g in groups]
    if ids:
        want = qp_int("g", 0)
        idx = ids.index(want) if want in ids else 0
        gid = st.selectbox(
            "SUNUCU / GRUP",
            ids,
            index=idx,
            format_func=lambda i: "⚡ " + next(g["name"] for g in groups if g["id"] == i),
        )
        st.query_params["g"] = str(gid)
    else:
        gid = None

    c_new, c_join = st.columns(2)
    with c_new.popover("➕ Kur", use_container_width=True):
        with st.form("ng", clear_on_submit=True):
            gn = st.text_input("Grup adı", placeholder="ör. Proje Ekibi")
            if st.form_submit_button("Oluştur", type="primary", use_container_width=True) and gn.strip():
                new_id = q(
                    "INSERT INTO groups(name,code,owner,created,notice) VALUES(?,?,?,?,?)",
                    (gn.strip(), secrets.token_hex(3).upper(), me["id"], time.time(), ""),
                    w=True,
                )
                q("INSERT INTO members VALUES(?,?)", (new_id, me["id"]), w=True)
                st.query_params["g"] = str(new_id)
                st.session_state["page"] = "chat"
                rr()

    with c_join.popover("🔗 Katıl", use_container_width=True):
        with st.form("jg", clear_on_submit=True):
            cd = st.text_input("Grup kodu", placeholder="ör. A1B2C3")
            if st.form_submit_button("Katıl", type="primary", use_container_width=True):
                g = q("SELECT * FROM groups WHERE code=?", (cd.strip().upper(),), one=True)
                if g:
                    q("INSERT OR IGNORE INTO members VALUES(?,?)", (g["id"], me["id"]), w=True)
                    st.query_params["g"] = str(g["id"])
                    st.session_state["page"] = "chat"
                    rr()
                else:
                    st.error("Kod bulunamadı.")

    if gid is not None:
        st.markdown(
            "<div style='font-size:0.7rem; color:#64748b; font-weight:700; margin:14px 0 6px; letter-spacing:.07em;'>KANALLAR</div>",
            unsafe_allow_html=True,
        )
        open_tasks = q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND status!='done'", (gid,), one=True)["c"]
        nav_items = [
            ("chat", "#  sohbet"),
            ("tasks", f"#  görevler  ({open_tasks})" if open_tasks else "#  görevler"),
            ("polls", "#  anketler"),
            ("notes", "#  notlar"),
            ("files", "#  dosyalar"),
            ("members", "#  üyeler-ve-davet"),
        ]
        for key, label in nav_items:
            active = st.session_state["page"] == key
            if st.button(label, key=f"nav_{key}", use_container_width=True, type="primary" if active else "secondary"):
                st.session_state["page"] = key
                rr()

    st.divider()

    # Alt Kullanıcı Paneli (Discord Tarzı)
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
        <div style="font-weight:600; font-size:0.88rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(me['name'])}</div>
        <div style="font-size:0.73rem; color:#94a3b8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{my_status}</div>
      </div>
    </div>
    """)

    u_c1, u_c2 = st.columns(2)
    with u_c1.popover("✏️ Durum", use_container_width=True):
        with st.form("st_form"):
            st_txt = st.text_input("Özel durumun", value=me["status_text"] or "", placeholder="ör. Kod yazıyor, Müsait…", max_chars=40)
            if st.form_submit_button("Kaydet", type="primary", use_container_width=True):
                q("UPDATE users SET status_text=? WHERE id=?", (st_txt.strip(), me["id"]), w=True)
                rr()
    if u_c2.button("🚪 Çıkış", use_container_width=True):
        q("DELETE FROM sessions WHERE token=?", (st.session_state.get("tok"),), w=True)
        st.session_state.clear()
        st.query_params.clear()
        rr()

# ---------- Grup Yoksa Karşılama ----------
if gid is None:
    render_html("""
    <div class="channel-bar">
      <div class="channel-title">
        <span class="channel-hash">⚡</span>
        <h2>Hoş geldin!</h2>
        <span class="channel-sub">Başlamak için sol üstten yeni grup kur veya davet linki/koduyla katıl.</span>
      </div>
    </div>
    """)
    st.stop()

G = next(g for g in groups if g["id"] == gid)
is_owner = G["owner"] == me["id"]
cnt_mem = q("SELECT COUNT(*) c FROM members WHERE gid=?", (gid,), one=True)["c"]
page = st.session_state["page"]

# =====================================================================
# 1. SOHBET (WhatsApp Web + Discord Hibrit)
# =====================================================================
if page == "chat":
    # Üst Kanal Başlığı + Sağda Kompakt Araç Tuşları
    h_left, h_tools = st.columns([3.3, 2.2])
    with h_left:
        render_html(f"""
        <div class="channel-bar" style="margin-bottom:0;">
          <div class="channel-title">
            <span class="channel-hash">#</span>
            <h2>sohbet</h2>
            <span class="channel-sub">{html.escape(G['name'])}</span>
          </div>
          <span class="pill">👥 {cnt_mem}</span>
        </div>
        """)
    with h_tools:
        t1, t2, t3, t4 = st.columns(4)
        with t1.popover("🔍", help="Mesajlarda ara", use_container_width=True):
            search_q = st.text_input("Sohbette ara", placeholder="Kelime yaz…", key=f"sq_{gid}")
        with t2.popover("📎", help="Sohbete görsel veya dosya at", use_container_width=True):
            with st.form(f"chat_up_{gid}", clear_on_submit=True):
                c_file = st.file_uploader("Fotoğraf / Dosya", key=f"cf_{gid}_{st.session_state.get('cfn', 0)}")
                c_cap = st.text_input("Açıklama (isteğe bağlı)", placeholder="Mesaj ekle…")
                if st.form_submit_button("Gönder", type="primary", use_container_width=True) and c_file:
                    fid = save_uploaded_file(gid, me["id"], c_file)
                    q(
                        "INSERT INTO messages(gid,uid,text,ts,reply_to,file_id) VALUES(?,?,?,?,?,?)",
                        (gid, me["id"], c_cap.strip(), time.time(), st.session_state.pop(f"reply_{gid}", None), fid),
                        w=True,
                    )
                    st.session_state["cfn"] = st.session_state.get("cfn", 0) + 1
                    rr()
        with t3.popover("↩️", help="Yanıtla veya mesaj sil", use_container_width=True):
            recent_m = q("SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 15", (gid,))
            if not recent_m:
                st.caption("Henüz mesaj yok.")
            else:
                sel_id = st.selectbox(
                    "Mesaj seç",
                    [m["id"] for m in recent_m],
                    format_func=lambda mid: next(
                        f"{uname(m['uid'])} ({fmt_hm(m['ts'])}): {(m['text'] or '📎 Dosya')[:36]}"
                        for m in recent_m if m["id"] == mid
                    ),
                )
                sel_obj = next(m for m in recent_m if m["id"] == sel_id)
                b_rep, b_del = st.columns(2)
                if b_rep.button("↩️ Yanıtla", use_container_width=True, type="primary"):
                    st.session_state[f"reply_{gid}"] = sel_id
                    rr()
                if (sel_obj["uid"] == me["id"] or is_owner) and b_del.button("🗑 Sil", use_container_width=True):
                    q("DELETE FROM messages WHERE id=?", (sel_id,), w=True)
                    rr()
        if t4.button("👥", help="Üye panelini aç/kapat", use_container_width=True, type="primary" if st.session_state["show_members"] else "secondary"):
            st.session_state["show_members"] = not st.session_state["show_members"]
            rr()

    if G["notice"]:
        render_html(f"<div class='notice-bar' style='margin-top:8px;'>📌 <strong>Sabit Duyuru:</strong> {html.escape(G['notice'])}</div>")

    # Canlı Sohbet + Sağda Çevrimiçi Üyeler Paneli
    @st.fragment(run_every=3)
    def live_chat_area(sq_text, show_mem_panel):
        touch_seen(me["id"])
        if show_mem_panel:
            col_chat, col_mem = st.columns([3.7, 1.15])
        else:
            col_chat = st.container()
            col_mem = None

        with col_chat:
            box = st.container(height=515, border=True)
            if sq_text.strip():
                ms = list(reversed(q(
                    "SELECT * FROM messages WHERE gid=? AND text LIKE ? ORDER BY id DESC LIMIT 100",
                    (gid, f"%{sq_text.strip()}%"),
                )))
            else:
                ms = q("SELECT * FROM (SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 150) ORDER BY id", (gid,))

            with box:
                if not ms:
                    st.caption("Henüz mesaj yok. İlk mesajı aşağıdan yazabilirsin 👋")
                else:
                    u_map = {r["id"]: r["name"] for r in q("SELECT id, name FROM users")}
                    f_map = {r["id"]: r for r in q("SELECT * FROM files WHERE gid=?", (gid,))}
                    m_map = {m["id"]: m for m in ms}

                    parts = ['<div class="chat-canvas">']
                    last_day = None
                    for m in ms:
                        dl = day_label(m["ts"])
                        if dl != last_day:
                            parts.append(f'<div class="date-sep"><span>{dl}</span></div>')
                            last_day = dl

                        mine = m["uid"] == me["id"]
                        name = u_map.get(m["uid"], "Kullanıcı")
                        col = ucolor(m["uid"])
                        init_ch = html.escape(name[0].upper()) if name else "?"
                        safe_name = html.escape(name)
                        hm = fmt_hm(m["ts"])

                        # Yanıtlanan mesaj (Alıntı)
                        quote_html = ""
                        if m["reply_to"]:
                            ref = m_map.get(m["reply_to"]) or q("SELECT * FROM messages WHERE id=?", (m["reply_to"],), one=True)
                            if ref:
                                ref_name = html.escape(u_map.get(ref["uid"], "Kullanıcı"))
                                ref_txt = html.escape((ref["text"] or "📎 Dosya")[:75])
                                quote_html = f'<div class="msg-quote"><strong>{ref_name}</strong><br>{ref_txt}</div>'
                            else:
                                quote_html = '<div class="msg-quote"><em>Silinmiş mesaj</em></div>'

                        # Ekli görsel veya dosya
                        att_html = ""
                        if m["file_id"] and m["file_id"] in f_map:
                            fobj = f_map[m["file_id"]]
                            fpath = UP / fobj["path"]
                            ext = Path(fobj["name"]).suffix.lower()
                            uri = img_data_uri(fpath, ext)
                            if uri:
                                att_html = f'<img src="{uri}" class="chat-img" />'
                            else:
                                att_html = f'<div class="chat-file-chip">📎 {html.escape(fobj["name"])}</div>'

                        body_html = f'<div class="msg-body">{format_chat_text(m["text"])}</div>' if m["text"] else ""

                        if mine:
                            parts.append(
                                f'<div class="msg-row mine">'
                                f'<div class="msg-bubble mine">'
                                f'<div class="msg-author" style="color:#5eead4;">{safe_name} (Sen)</div>'
                                f'{quote_html}{body_html}{att_html}'
                                f'<div class="msg-foot"><span>{hm}</span><span class="ticks">✓✓</span></div>'
                                f'</div></div>'
                            )
                        else:
                            parts.append(
                                f'<div class="msg-row other">'
                                f'<div class="msg-avatar" style="background:{col};">{init_ch}</div>'
                                f'<div class="msg-bubble other">'
                                f'<div class="msg-author" style="color:{col};">{safe_name}</div>'
                                f'{quote_html}{body_html}{att_html}'
                                f'<div class="msg-foot"><span>{hm}</span></div>'
                                f'</div></div>'
                            )
                    parts.append("</div>")
                    render_html("\n".join(parts))

        if col_mem is not None:
            with col_mem:
                with st.container(height=515, border=True):
                    now_ts = time.time()
                    mems = q(
                        "SELECT u.id, u.name, u.last_seen, u.status_text FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name",
                        (gid,),
                    )
                    online = [r for r in mems if (now_ts - (r["last_seen"] or 0)) <= 120]
                    offline = [r for r in mems if (now_ts - (r["last_seen"] or 0)) > 120]

                    m_parts = [f'<div class="m-sec">Çevrimiçi — {len(online)}</div>']
                    for r in online:
                        col = ucolor(r["id"])
                        ich = html.escape(r["name"][0].upper())
                        crown = " 👑" if r["id"] == G["owner"] else ""
                        st_sub = html.escape(r["status_text"] or "Aktif")
                        m_parts.append(
                            f'<div class="m-row">'
                            f'<div class="avatar-wrap"><div class="avatar-circle" style="background:{col};">{ich}</div><span class="dot-on"></span></div>'
                            f'<div><div class="m-name">{html.escape(r["name"])}{crown}</div><div class="m-sub">{st_sub}</div></div>'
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
                                f'<div class="m-row" style="opacity:0.6;">'
                                f'<div class="avatar-wrap"><div class="avatar-circle" style="background:{col};">{ich}</div><span class="dot-off"></span></div>'
                                f'<div><div class="m-name">{html.escape(r["name"])}{crown}</div><div class="m-sub">{ls}</div></div>'
                                f'</div>'
                            )
                    render_html("\n".join(m_parts))

    live_chat_area(search_q, st.session_state["show_members"])

    # Aktif Yanıtlama Çubuğu
    rep_id = st.session_state.get(f"reply_{gid}")
    if rep_id:
        ref = q("SELECT * FROM messages WHERE id=?", (rep_id,), one=True)
        if ref:
            rc1, rc2 = st.columns([8, 1])
            with rc1:
                render_html(
                    f"<div class='reply-banner'>↩️ <strong>{html.escape(uname(ref['uid']))}</strong> yanıtlanıyor: "
                    f"{html.escape((ref['text'] or '📎 Dosya')[:90])}</div>"
                )
            if rc2.button("✖", key=f"creply_{gid}", use_container_width=True):
                st.session_state.pop(f"reply_{gid}", None)
                rr()

    if (msg := st.chat_input("Mesaj yaz… (@isim ile etiketleyebilirsin)", key=f"ci_{gid}")) and msg.strip():
        q(
            "INSERT INTO messages(gid,uid,text,ts,reply_to,file_id) VALUES(?,?,?,?,?,?)",
            (gid, me["id"], msg.strip(), time.time(), st.session_state.pop(f"reply_{gid}", None), None),
            w=True,
        )
        rr()

# =====================================================================
# 2. GÖREVLER (KANBAN)
# =====================================================================
elif page == "tasks":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">#</span><h2>görevler</h2><span class="channel-sub">{html.escape(G['name'])}</span></div>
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
    PRIOS = {"high": ("Yüksek", "tag-high"), "mid": ("Orta", "tag-mid"), "low": ("Düşük", "tag-low")}
    COLS = [("todo", "📋 Yapılacak"), ("doing", "🔨 Sürüyor"), ("done", "✅ Bitti")]

    with st.container(border=True):
        with st.form("nt", clear_on_submit=True):
            c = st.columns([3.2, 1.5, 1.5, 1.3, 1])
            ti = c[0].text_input("Görev", placeholder="Yeni görev başlığı…", label_visibility="collapsed")
            du = c[1].date_input("Tarih", value=None, label_visibility="collapsed")
            wh = c[2].selectbox("Kişi", [None] + mem, format_func=lambda i: "Atanmadı" if i is None else uname(i), label_visibility="collapsed")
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
                        meta.append("👤 " + uname(t["assignee"]))
                    if meta:
                        st.caption(" · ".join(meta))
                    b = st.columns(3)
                    if i > 0 and b[0].button("←", key=f"tl_{t['id']}", use_container_width=True):
                        q("UPDATE tasks SET status=? WHERE id=?", (COLS[i - 1][0], t["id"]), w=True)
                        rr()
                    if i < 2 and b[1].button("→", key=f"tr_{t['id']}", use_container_width=True):
                        q("UPDATE tasks SET status=? WHERE id=?", (COLS[i + 1][0], t["id"]), w=True)
                        rr()
                    if b[2].button("🗑", key=f"td_{t['id']}", use_container_width=True):
                        q("DELETE FROM tasks WHERE id=?", (t["id"],), w=True)
                        rr()

# =====================================================================
# 3. ANKETLER
# =====================================================================
elif page == "polls":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">#</span><h2>anketler</h2><span class="channel-sub">{html.escape(G['name'])}</span></div>
      <span class="pill">Oylama</span>
    </div>
    """)
    with st.expander("➕ Yeni Anket Oluştur", expanded=False):
        with st.form("np", clear_on_submit=True):
            pq = st.text_input("Anket Sorusu", placeholder="Örn: Toplantı saat kaçta olsun?")
            po = st.text_area("Seçenekler (her satıra bir seçenek)", placeholder="19:00\n20:30\n21:00", height=110)
            if st.form_submit_button("Anketi Başlat", type="primary"):
                opts = [x.strip() for x in po.splitlines() if x.strip()]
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
            pc1.markdown(f"### {p['question']}")
            pc1.caption(f"Oluşturan: {uname(p['uid'])} · {fmt_dt(p['ts'])}")
            if (p["uid"] == me["id"] or is_owner) and pc2.button("🗑 Sil", key=f"dp_{p['id']}", use_container_width=True):
                q("DELETE FROM poll_votes WHERE pid=?", (p["id"],), w=True)
                q("DELETE FROM poll_options WHERE pid=?", (p["id"],), w=True)
                q("DELETE FROM polls WHERE id=?", (p["id"],), w=True)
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
# 4. NOTLAR
# =====================================================================
elif page == "notes":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">#</span><h2>notlar</h2><span class="channel-sub">{html.escape(G['name'])}</span></div>
      <span class="pill">Markdown</span>
    </div>
    """)
    notes = q("SELECT * FROM notes WHERE gid=? ORDER BY ts DESC", (gid,))
    L, R = st.columns([1.2, 3])
    sk = f"note_{gid}"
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
                "📄 " + (n["title"] or "Adsız"),
                key=f"nb_{n['id']}",
                use_container_width=True,
                type="primary" if st.session_state.get(sk) == n["id"] else "secondary",
            ):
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
                    st.markdown(f"## {n['title']}")
                    st.markdown(n["body"] or "*Henüz içerik eklenmemiş.*")
            else:
                with st.form(f"nf_{n['id']}"):
                    ti = st.text_input("Başlık", n["title"])
                    bo = st.text_area("İçerik (Markdown destekler)", n["body"], height=360)
                    c1, c2 = st.columns(2)
                    if c1.form_submit_button("💾 Kaydet", type="primary", use_container_width=True):
                        q("UPDATE notes SET title=?,body=?,uid=?,ts=? WHERE id=?", (ti.strip() or "Adsız", bo, me["id"], time.time(), n["id"]), w=True)
                        st.toast("Not kaydedildi!")
                        rr()
                    if c2.form_submit_button("🗑 Sil", use_container_width=True):
                        q("DELETE FROM notes WHERE id=?", (n["id"],), w=True)
                        st.session_state.pop(sk, None)
                        rr()
            st.caption(f"Son düzenleyen: {uname(n['uid'])} · {fmt_dt(n['ts'])}")

# =====================================================================
# 5. DOSYALAR
# =====================================================================
elif page == "files":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">#</span><h2>dosyalar</h2><span class="channel-sub">{html.escape(G['name'])}</span></div>
      <span class="pill">Ortak Depo</span>
    </div>
    """)
    uk = f"uk_{gid}_{st.session_state.get('upn', 0)}"
    with st.container(border=True):
        up = st.file_uploader("Dosya yükle", accept_multiple_files=True, key=uk)
        if up and st.button("⬆ Seçilenleri Yükle", type="primary"):
            for f in up:
                save_uploaded_file(gid, me["id"], f)
            st.session_state["upn"] = st.session_state.get("upn", 0) + 1
            st.toast("Dosyalar yüklendi!")
            rr()

    files = q("SELECT * FROM files WHERE gid=? ORDER BY ts DESC", (gid,))
    if not files:
        st.info("Henüz yüklenmiş dosya yok.")
    for f in files:
        p = UP / f["path"]
        ext = Path(f["name"]).suffix.lower()
        with st.container(border=True):
            c = st.columns([4.5, 1.5, 1, 1])
            c[0].markdown(f"📄 **{f['name']}**  \n`{uname(f['uid'])}` · {fmt_dt(f['ts'])}")
            sz = f"{f['size'] / 1048576:.1f} MB" if f["size"] > 1048576 else f"{max(1, f['size'] // 1024)} KB"
            c[1].caption(sz)
            if p.exists():
                c[2].download_button("⬇", data=p.read_bytes(), file_name=f["name"], key=f"dl_{f['id']}", use_container_width=True)
            if (f["uid"] == me["id"] or is_owner) and c[3].button("🗑", key=f"fd_{f['id']}", use_container_width=True):
                p.unlink(missing_ok=True)
                q("DELETE FROM files WHERE id=?", (f["id"],), w=True)
                rr()
            if p.exists() and ext in IMG_EXTS:
                st.image(str(p), width=320)

# =====================================================================
# 6. ÜYELER & DAVET
# =====================================================================
elif page == "members":
    render_html(f"""
    <div class="channel-bar">
      <div class="channel-title"><span class="channel-hash">#</span><h2>üyeler-ve-davet</h2><span class="channel-sub">{html.escape(G['name'])}</span></div>
      <span class="pill">👥 {cnt_mem} Üye</span>
    </div>
    """)
    with st.container(border=True):
        st.markdown("#### 🔗 Arkadaşlarını Davet Et")
        st.caption("Sağ üstteki kopyala simgesine basıp linki direkt WhatsApp veya Discord'dan atabilirsin:")
        st.code(invite_link(G["code"]), language=None)
        ci1, ci2 = st.columns([4, 1.5])
        ci1.caption(f"Alternatif grup kodu: **{G['code']}**")
        if is_owner and ci2.button("🔄 Kodu Yenile", use_container_width=True):
            q("UPDATE groups SET code=? WHERE id=?", (secrets.token_hex(3).upper(), gid), w=True)
            st.toast("Davet linki yenilendi!")
            rr()

    st.markdown(f"#### 👥 Grup Üyeleri ({cnt_mem})")
    now_ts = time.time()
    members = q(
        "SELECT u.id, u.name, u.last_seen, u.status_text FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name",
        (gid,),
    )
    for r in members:
        contrib = (
            q("SELECT COUNT(*) c FROM messages WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
            + q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
            + q("SELECT COUNT(*) c FROM notes WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
            + q("SELECT COUNT(*) c FROM files WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
        )
        is_on = (now_ts - (r["last_seen"] or 0)) <= 120
        dot_cls = "dot-on" if is_on else "dot-off"
        seen_txt = "Çevrimiçi" if is_on else (f"Son görülme: {fmt_dt(r['last_seen'])}" if r["last_seen"] else "Çevrimdışı")
        with st.container(border=True):
            c1, c2 = st.columns([6, 1.2])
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
                q("DELETE FROM members WHERE gid=? AND uid=?", (gid, r["id"]), w=True)
                rr()

    st.markdown("#### ⚙️ Grup Ayarları")
    with st.container(border=True):
        if is_owner:
            with st.form("g_settings"):
                new_name = st.text_input("Grup Adı", value=G["name"])
                new_notice = st.text_input("Sabit Sohbet Duyurusu (boş bırakırsan gizlenir)", value=G["notice"] or "")
                if st.form_submit_button("Ayarları Kaydet", type="primary"):
                    if new_name.strip():
                        q("UPDATE groups SET name=?, notice=? WHERE id=?", (new_name.strip(), new_notice.strip(), gid), w=True)
                        st.toast("Ayarlar kaydedildi!")
                        rr()
            st.divider()
            with st.expander("⚠️ Tehlikeli Bölge: Grubu Sil"):
                st.warning("Bu işlem grubu ve içindeki tüm sohbet, görev, not ve dosyaları kalıcı olarak siler.")
                if st.button("Grubu Kalıcı Olarak Sil", type="primary"):
                    for f in q("SELECT path FROM files WHERE gid=?", (gid,)):
                        (UP / f["path"]).unlink(missing_ok=True)
                    for pid_row in q("SELECT id FROM polls WHERE gid=?", (gid,)):
                        q("DELETE FROM poll_votes WHERE pid=?", (pid_row["id"],), w=True)
                        q("DELETE FROM poll_options WHERE pid=?", (pid_row["id"],), w=True)
                    for tbl in ("polls", "files", "notes", "tasks", "messages", "members"):
                        q(f"DELETE FROM {tbl} WHERE gid=?", (gid,), w=True)
                    q("DELETE FROM groups WHERE id=?", (gid,), w=True)
                    st.query_params.pop("g", None)
                    rr()
        else:
            if st.button("🚪 Gruptan Ayrıl"):
                q("DELETE FROM members WHERE gid=? AND uid=?", (gid, me["id"]), w=True)
                st.query_params.pop("g", None)
                rr()
