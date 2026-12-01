"""Ekip Çalışma Alanı v4 - Modern Arayüz, Grup Sohbeti, Görevler, Anketler, Notlar, Dosyalar."""
import hashlib, hmac, html, os, secrets, shutil, sqlite3, time, uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
import streamlit as st

DATA = Path(os.environ.get("DATA_DIR", "data"))
UP = DATA / "uploads"
BK = DATA / "backups"
for d in (DATA, UP, BK):
    d.mkdir(parents=True, exist_ok=True)
DB = DATA / "ekip2.db"

st.set_page_config(page_title="Ekip Alanı", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")

def render_html(markup: str):
    """Satır başı boşluklarını temizleyerek Markdown'ın HTML'i kod bloğuna çevirmesini engeller."""
    clean = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)

# ---------- Modern & Tutarlı Koyu Tema CSS ----------
render_html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
  --bg-main: #09090b;
  --bg-panel: #111114;
  --bg-card: #18181b;
  --bg-hover: #222227;
  --border: #27272a;
  --border-light: #3f3f46;
  --text-main: #f4f4f5;
  --text-muted: #a1a1aa;
  --accent: #6366f1;
  --accent-hover: #4f46e5;
}

html, body, [class*="css"] {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  color: var(--text-main);
}

.stApp, [data-testid="stAppViewContainer"] {
  background-color: var(--bg-main) !important;
  color: var(--text-main) !important;
}

[data-testid="stHeader"] {
  background: rgba(9, 9, 11, 0.85) !important;
  backdrop-filter: blur(10px);
}

.block-container {
  padding-top: 1.4rem !important;
  padding-bottom: 2.5rem !important;
  max-width: 1200px;
}

/* Sidebar */
[data-testid="stSidebar"] {
  background-color: var(--bg-panel) !important;
  border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] * {
  color: var(--text-main);
}

/* Inputs & Selectboxes */
input, textarea, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea,
[data-baseweb="select"] > div {
  background-color: var(--bg-card) !important;
  color: var(--text-main) !important;
  border-color: var(--border) !important;
  border-radius: 10px !important;
}
input::placeholder, textarea::placeholder {
  color: #71717a !important;
}
label, .stTextInput label, .stSelectbox label, .stTextArea label, .stDateInput label {
  color: var(--text-muted) !important;
  font-size: 0.84rem !important;
  font-weight: 500 !important;
}

/* Buttons */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  border-radius: 10px !important;
  font-weight: 500 !important;
  border: 1px solid var(--border) !important;
  background-color: var(--bg-card) !important;
  color: var(--text-main) !important;
  transition: all 0.15s ease !important;
}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
  background-color: var(--bg-hover) !important;
  border-color: var(--border-light) !important;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background-color: var(--accent) !important;
  border-color: var(--accent) !important;
  color: #ffffff !important;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
  background-color: var(--accent-hover) !important;
  border-color: var(--accent-hover) !important;
}

/* Containers / Cards */
[data-testid="stVerticalBlockBorderWrapper"] {
  background-color: var(--bg-panel) !important;
  border: 1px solid var(--border) !important;
  border-radius: 14px !important;
}

/* Expanders */
[data-testid="stExpander"] {
  background-color: var(--bg-card) !important;
  border: 1px solid var(--border) !important;
  border-radius: 12px !important;
}

/* Chat Input */
[data-testid="stBottom"], [data-testid="stBottom"] > div {
  background-color: var(--bg-main) !important;
}
[data-testid="stChatInput"] {
  background-color: var(--bg-card) !important;
  border: 1px solid var(--border-light) !important;
  border-radius: 14px !important;
}
[data-testid="stChatInput"] textarea {
  color: var(--text-main) !important;
}

/* Page Header */
.top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  background: var(--bg-panel);
  border: 1px solid var(--border);
  border-radius: 14px;
  margin-bottom: 16px;
}
.top-bar h2 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 700;
  color: var(--text-main);
  letter-spacing: -0.02em;
}
.top-bar p {
  margin: 3px 0 0;
  font-size: 0.85rem;
  color: var(--text-muted);
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: rgba(99, 102, 241, 0.14);
  color: #a5b4fc;
  border: 1px solid rgba(99, 102, 241, 0.3);
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 600;
}

/* Notice Banner */
.notice-bar {
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.28);
  color: #fde68a;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 0.88rem;
  margin-bottom: 12px;
}

/* User Chip in Sidebar */
.user-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 12px;
  margin-bottom: 10px;
}
.avatar-sm {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.88rem;
  color: #09090b;
  flex-shrink: 0;
}

/* Chat Stream */
.chat-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 6px 4px;
}
.date-sep {
  display: flex;
  justify-content: center;
  margin: 8px 0;
}
.date-sep span {
  background: var(--bg-card);
  border: 1px solid var(--border);
  color: var(--text-muted);
  font-size: 0.74rem;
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
.msg-row.mine {
  justify-content: flex-end;
}
.msg-row.other {
  justify-content: flex-start;
}
.msg-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.8rem;
  color: #09090b;
  flex-shrink: 0;
  margin-bottom: 2px;
}
.msg-bubble {
  max-width: 72%;
  min-width: 120px;
  padding: 9px 13px 7px 13px;
  border-radius: 15px;
  word-wrap: break-word;
  overflow-wrap: break-word;
}
.msg-bubble.mine {
  background: #312e81;
  border: 1px solid #4338ca;
  color: #f4f4f5;
  border-bottom-right-radius: 4px;
}
.msg-bubble.other {
  background: #1c1c21;
  border: 1px solid #2e2e36;
  color: #e4e4e7;
  border-bottom-left-radius: 4px;
}
.msg-author {
  font-size: 0.78rem;
  font-weight: 700;
  margin-bottom: 3px;
  line-height: 1.2;
}
.msg-body {
  font-size: 0.93rem;
  line-height: 1.48;
  color: #f4f4f5;
}
.msg-foot {
  text-align: right;
  font-size: 0.69rem;
  color: rgba(244, 244, 245, 0.55);
  margin-top: 4px;
}

/* Badges */
.tag-high { background: rgba(239,68,68,.15); color: #fca5a5; padding: 2px 8px; border-radius: 6px; font-size: 0.74rem; font-weight: 600; }
.tag-mid  { background: rgba(245,158,11,.15); color: #fcd34d; padding: 2px 8px; border-radius: 6px; font-size: 0.74rem; font-weight: 600; }
.tag-low  { background: rgba(16,185,129,.15); color: #6ee7b7; padding: 2px 8px; border-radius: 6px; font-size: 0.74rem; font-weight: 600; }

/* Stats */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin-bottom: 16px;
}
.kpi-box {
  background: var(--bg-panel);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px 14px;
}
.kpi-title { font-size: 0.75rem; color: var(--text-muted); font-weight: 500; }
.kpi-num { font-size: 1.35rem; font-weight: 700; color: var(--text-main); margin-top: 2px; }

@media (max-width: 768px) {
  .kpi-grid { grid-template-columns: repeat(2, 1fr); }
  .msg-bubble { max-width: 86%; }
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

@st.cache_resource
def init_db():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, pw TEXT, salt TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid INTEGER, expires REAL);
    CREATE TABLE IF NOT EXISTS groups(id INTEGER PRIMARY KEY, name TEXT, code TEXT UNIQUE, owner INTEGER, created REAL, notice TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS members(gid INTEGER, uid INTEGER, PRIMARY KEY(gid, uid));
    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, gid INTEGER, uid INTEGER, text TEXT, ts REAL);
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, gid INTEGER, title TEXT, due TEXT, status TEXT DEFAULT 'todo', assignee INTEGER, uid INTEGER, ts REAL, priority TEXT DEFAULT 'mid');
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, gid INTEGER, title TEXT, body TEXT, uid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, gid INTEGER, name TEXT, path TEXT, size INTEGER, uid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS polls(id INTEGER PRIMARY KEY, gid INTEGER, question TEXT, uid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS poll_options(id INTEGER PRIMARY KEY, pid INTEGER, text TEXT);
    CREATE TABLE IF NOT EXISTS poll_votes(pid INTEGER, uid INTEGER, oid INTEGER, PRIMARY KEY(pid, uid));
    """)
    for alter in (
        "ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'mid'",
        "ALTER TABLE groups ADD COLUMN notice TEXT DEFAULT ''",
    ):
        try:
            c.execute(alter)
        except sqlite3.OperationalError:
            pass
    c.commit()
    c.close()
    day = BK / f"ekip-{date.today().isoformat()}.db"
    if DB.exists() and not day.exists():
        shutil.copy2(DB, day)
        for old in sorted(BK.glob("ekip-*.db"))[:-7]:
            old.unlink(missing_ok=True)
    return True

init_db()

# ---------- Yardımcı Fonksiyonlar ----------
PALETTE = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#2dd4bf", "#818cf8"]
def ucolor(uid): return PALETTE[int(uid) % len(PALETTE)]
def hp(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()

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
    q("INSERT INTO users(name,pw,salt,created) VALUES(?,?,?,?)", (n, hp(p, s), s, time.time()), w=True)
    return None

def login(n, p):
    u = q("SELECT * FROM users WHERE name=?", (n.strip(),), one=True)
    if not u or not hmac.compare_digest(u["pw"], hp(p, u["salt"])):
        return None
    t = secrets.token_urlsafe(24)
    q("INSERT INTO sessions VALUES(?,?,?)", (t, u["id"], time.time() + 30 * 86400), w=True)
    return u["id"], t

def me_():
    if "uid" not in st.session_state and (t := st.query_params.get("t")):
        s = q("SELECT * FROM sessions WHERE token=? AND expires>?", (t, time.time()), one=True)
        if s:
            st.session_state.update(uid=s["uid"], tok=t)
    return q("SELECT * FROM users WHERE id=?", (st.session_state["uid"],), one=True) if "uid" in st.session_state else None

def uname(uid):
    r = q("SELECT name FROM users WHERE id=?", (uid,), one=True)
    return r["name"] if r else "Bilinmeyen"

def fmt_dt(ts): return datetime.fromtimestamp(ts).strftime("%d.%m %H:%M")
def fmt_hm(ts): return datetime.fromtimestamp(ts).strftime("%H:%M")

def day_label(ts):
    d = datetime.fromtimestamp(ts).date()
    today = date.today()
    if d == today:
        return "Bugün"
    if d == today - timedelta(days=1):
        return "Dün"
    return d.strftime("%d.%m.%Y")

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

def rr():
    st.rerun()

# Davet kodunu oturumda sakla ki giriş/kayıt sırasında kaybolmasın
if raw_inv := st.query_params.get("davet"):
    st.session_state["pending_invite"] = raw_inv.strip().upper()

# ---------- Giriş / Kayıt Ekranı ----------
me = me_()
if not me:
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        render_html("""
        <div style="text-align:center; padding: 28px 0 18px;">
          <div style="font-size:2.4rem;">⚡</div>
          <h1 style="margin:6px 0 4px; font-size:1.8rem; color:#f4f4f5;">Ekip Alanı</h1>
          <p style="margin:0; color:#a1a1aa; font-size:0.92rem;">Sohbet, görevler, anketler, notlar ve dosyalar tek yerde.</p>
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

# ---------- Kenar Çubuğu ----------
groups = q("SELECT g.* FROM groups g JOIN members m ON m.gid=g.id WHERE m.uid=? ORDER BY g.name", (me["id"],))
if "page" not in st.session_state:
    st.session_state["page"] = "chat"

with st.sidebar:
    my_col = ucolor(me["id"])
    my_init = html.escape(me["name"][0].upper())
    render_html(f"""
    <div class="user-chip">
      <div class="avatar-sm" style="background:{my_col};">{my_init}</div>
      <div style="overflow:hidden;">
        <div style="font-weight:600; font-size:0.92rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(me['name'])}</div>
        <div style="font-size:0.74rem; color:#10b981;">● Çevrimiçi</div>
      </div>
    </div>
    """)

    ids = [g["id"] for g in groups]
    if ids:
        want = qp_int("g", 0)
        idx = ids.index(want) if want in ids else 0
        gid = st.selectbox("Çalışma Alanı", ids, index=idx, format_func=lambda i: "⚡ " + next(g["name"] for g in groups if g["id"] == i))
        st.query_params["g"] = str(gid)
    else:
        gid = None

    if gid is not None:
        st.markdown("<div style='font-size:0.74rem; color:#71717a; font-weight:600; margin:12px 0 6px; text-transform:uppercase; letter-spacing:.05em;'>Menü</div>", unsafe_allow_html=True)
        open_tasks = q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND status!='done'", (gid,), one=True)["c"]
        nav_items = [
            ("chat", "💬  Sohbet"),
            ("tasks", f"✅  Görevler ({open_tasks})" if open_tasks else "✅  Görevler"),
            ("polls", "📊  Anketler"),
            ("notes", "📝  Notlar"),
            ("files", "📎  Dosyalar"),
            ("members", "👥  Üyeler & Davet"),
        ]
        for key, label in nav_items:
            active = st.session_state["page"] == key
            if st.button(label, key=f"nav_{key}", use_container_width=True, type="primary" if active else "secondary"):
                st.session_state["page"] = key
                rr()

    st.divider()
    with st.expander("➕ Yeni Grup Kur", expanded=not ids):
        with st.form("ng", clear_on_submit=True):
            gn = st.text_input("Grup adı", placeholder="ör. Yazılım Ekibi")
            if st.form_submit_button("Grubu Oluştur", type="primary", use_container_width=True) and gn.strip():
                new_id = q(
                    "INSERT INTO groups(name,code,owner,created,notice) VALUES(?,?,?,?,?)",
                    (gn.strip(), secrets.token_hex(3).upper(), me["id"], time.time(), ""),
                    w=True,
                )
                q("INSERT INTO members VALUES(?,?)", (new_id, me["id"]), w=True)
                st.query_params["g"] = str(new_id)
                st.session_state["page"] = "chat"
                rr()

    with st.expander("🔗 Kod ile Katıl"):
        with st.form("jg", clear_on_submit=True):
            cd = st.text_input("Grup kodu", placeholder="ör. A1B2C3")
            if st.form_submit_button("Katıl", use_container_width=True):
                g = q("SELECT * FROM groups WHERE code=?", (cd.strip().upper(),), one=True)
                if g:
                    q("INSERT OR IGNORE INTO members VALUES(?,?)", (g["id"], me["id"]), w=True)
                    st.query_params["g"] = str(g["id"])
                    st.session_state["page"] = "chat"
                    rr()
                else:
                    st.error("Bu koda ait grup bulunamadı.")

    if st.button("🚪 Çıkış Yap", use_container_width=True):
        q("DELETE FROM sessions WHERE token=?", (st.session_state.get("tok"),), w=True)
        st.session_state.clear()
        st.query_params.clear()
        rr()

# ---------- Grup Yoksa Karşılama ----------
if gid is None:
    render_html("""
    <div class="top-bar">
      <div>
        <h2>👋 Hoş geldin!</h2>
        <p>Başlamak için sol menüden yeni bir grup oluştur veya arkadaşından aldığın davet linkiyle katıl.</p>
      </div>
    </div>
    """)
    st.stop()

G = next(g for g in groups if g["id"] == gid)
is_owner = G["owner"] == me["id"]
cnt_mem = q("SELECT COUNT(*) c FROM members WHERE gid=?", (gid,), one=True)["c"]
cnt_msg = q("SELECT COUNT(*) c FROM messages WHERE gid=?", (gid,), one=True)["c"]
cnt_tsk = q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND status!='done'", (gid,), one=True)["c"]
cnt_fil = q("SELECT COUNT(*) c FROM files WHERE gid=?", (gid,), one=True)["c"]
page = st.session_state["page"]

# ---------- Üst Bilgi Çubuğu ----------
page_titles = {
    "chat": ("💬 Grup Sohbeti", f"{G['name']} · Mesajlar 3 saniyede bir güncellenir"),
    "tasks": ("✅ Görev Panosu", f"{G['name']} · İşleri takip et ve ekibe ata"),
    "polls": ("📊 Anketler", f"{G['name']} · Ekipçe hızlı karar al"),
    "notes": ("📝 Ortak Notlar", f"{G['name']} · Markdown destekli ekip dokümanları"),
    "files": ("📎 Dosya Deposu", f"{G['name']} · Görsel ve dosya paylaşımı"),
    "members": ("👥 Üyeler & Ayarlar", f"{G['name']} · Davet linki ve grup yönetimi"),
}
pt, ps = page_titles.get(page, (G["name"], ""))
render_html(f"""
<div class="top-bar">
  <div>
    <h2>{html.escape(pt)}</h2>
    <p>{html.escape(ps)}</p>
  </div>
  <span class="pill">👥 {cnt_mem} Üye · Kod: {html.escape(G['code'])}</span>
</div>
""")

# =====================================================================
# 1. SOHBET
# =====================================================================
if page == "chat":
    if G["notice"]:
        render_html(f"<div class='notice-bar'>📌 <strong>Duyuru:</strong> {html.escape(G['notice'])}</div>")

    c_srch, c_mng = st.columns([4, 1])
    search_q = c_srch.text_input("Ara", placeholder="🔍 Mesajlarda ara…", label_visibility="collapsed", key=f"sq_{gid}")
    show_manage = c_mng.toggle("🗑 Yönet", key=f"mg_{gid}")

    @st.fragment(run_every=3)
    def render_chat(sq_text):
        box = st.container(height=500, border=True)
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
                return

            # Kullanıcı isimlerini tek sorguda önbellekle
            u_map = {r["id"]: r["name"] for r in q("SELECT id, name FROM users")}
            parts = ['<div class="chat-list">']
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
                safe_body = html.escape(m["text"]).replace("\n", "<br>")
                hm = fmt_hm(m["ts"])

                if mine:
                    parts.append(
                        f'<div class="msg-row mine">'
                        f'<div class="msg-bubble mine">'
                        f'<div class="msg-author" style="color:#c7d2fe;">{safe_name} (Sen)</div>'
                        f'<div class="msg-body">{safe_body}</div>'
                        f'<div class="msg-foot">{hm}</div>'
                        f'</div></div>'
                    )
                else:
                    parts.append(
                        f'<div class="msg-row other">'
                        f'<div class="msg-avatar" style="background:{col};">{init_ch}</div>'
                        f'<div class="msg-bubble other">'
                        f'<div class="msg-author" style="color:{col};">{safe_name}</div>'
                        f'<div class="msg-body">{safe_body}</div>'
                        f'<div class="msg-foot">{hm}</div>'
                        f'</div></div>'
                    )
            parts.append("</div>")
            render_html("\n".join(parts))

    render_chat(search_q)

    if show_manage:
        with st.container(border=True):
            st.caption("Silmek istediğin mesajı seç (kendi mesajlarını veya grup sahibiysen tüm mesajları silebilirsin):")
            recent = q("SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 12", (gid,))
            for mm in recent:
                if mm["uid"] == me["id"] or is_owner:
                    mc1, mc2 = st.columns([6, 1])
                    mc1.markdown(f"**{uname(mm['uid'])}** · `{fmt_dt(mm['ts'])}` — {mm['text'][:90]}")
                    if mc2.button("Sil", key=f"delm_{mm['id']}", use_container_width=True):
                        q("DELETE FROM messages WHERE id=?", (mm["id"],), w=True)
                        rr()

    if (msg := st.chat_input("Mesajını yaz ve Enter'a bas…", key=f"ci_{gid}")) and msg.strip():
        q("INSERT INTO messages(gid,uid,text,ts) VALUES(?,?,?,?)", (gid, me["id"], msg.strip(), time.time()), w=True)
        rr()

# =====================================================================
# 2. GÖREVLER (KANBAN)
# =====================================================================
elif page == "tasks":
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
    today = date.today().isoformat()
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
                        f"<strong style='font-size:0.94rem;'>{html.escape(t['title'])}</strong>"
                        f"<span class='{p_cls}'>{p_lbl}</span>"
                        f"</div>"
                    )
                    meta = []
                    if t["due"]:
                        meta.append(("🔴 " if t["due"] < today and k != "done" else "📅 ") + t["due"])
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
    with st.expander("➕ Yeni Anket Oluştur", expanded=False):
        with st.form("np", clear_on_submit=True):
            pq = st.text_input("Anket Sorusu", placeholder="Örn: Toplantıyı saat kaçta yapalım?")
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
            st.info("Soldan bir not seç veya yeni bir not oluştur.")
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
    uk = f"uk_{gid}_{st.session_state.get('upn', 0)}"
    with st.container(border=True):
        up = st.file_uploader("Dosya yükle", accept_multiple_files=True, key=uk)
        if up and st.button("⬆ Seçilenleri Yükle", type="primary"):
            for f in up:
                sn = f"{uuid.uuid4().hex}_{Path(f.name).name}"
                with open(UP / sn, "wb") as o:
                    shutil.copyfileobj(f, o, 1 << 20)
                q("INSERT INTO files(gid,name,path,size,uid,ts) VALUES(?,?,?,?,?,?)", (gid, f.name, sn, f.size, me["id"], time.time()), w=True)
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
            if p.exists() and ext in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                st.image(str(p), width=320)

# =====================================================================
# 6. ÜYELER & AYARLAR
# =====================================================================
elif page == "members":
    with st.container(border=True):
        st.markdown("#### 🔗 Arkadaşlarını Davet Et")
        st.caption("Aşağıdaki linkin sağ üst köşesindeki kopyala simgesine basıp arkadaşlarına gönderebilirsin:")
        st.code(invite_link(G["code"]), language=None)
        ci1, ci2 = st.columns([4, 1.5])
        ci1.caption(f"Alternatif grup kodu: **{G['code']}**")
        if is_owner and ci2.button("🔄 Linki Yenile", use_container_width=True):
            q("UPDATE groups SET code=? WHERE id=?", (secrets.token_hex(3).upper(), gid), w=True)
            st.toast("Davet kodu yenilendi!")
            rr()

    st.markdown(f"#### 👥 Grup Üyeleri ({cnt_mem})")
    members = q("SELECT u.id, u.name FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name", (gid,))
    for r in members:
        contrib = (
            q("SELECT COUNT(*) c FROM messages WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
            + q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
            + q("SELECT COUNT(*) c FROM notes WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
            + q("SELECT COUNT(*) c FROM files WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"]
        )
        with st.container(border=True):
            c1, c2 = st.columns([6, 1.2])
            role_tag = "👑 Kurucu" if r["id"] == G["owner"] else "Üye"
            col = ucolor(r["id"])
            init_ch = html.escape(r["name"][0].upper())
            with c1:
                render_html(
                    f"<div style='display:flex; align-items:center; gap:10px;'>"
                    f"<div class='avatar-sm' style='background:{col};'>{init_ch}</div>"
                    f"<div><strong>{html.escape(r['name'])}</strong> <span style='color:#a1a1aa; font-size:0.8rem;'>· {role_tag}</span>"
                    f"<div style='font-size:0.78rem; color:#71717a;'>{contrib} katkı</div></div></div>"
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
                        st.toast("Grup ayarları güncellendi!")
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
