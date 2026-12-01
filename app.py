"""Ekip Çalışma Alanı v3 - Modern Arayüz, Grup Sohbeti, Plan, Anketler, Notlar, Dosyalar."""
import hashlib, hmac, html, os, secrets, shutil, sqlite3, time, uuid
from datetime import date, datetime
from pathlib import Path
import streamlit as st

DATA = Path(os.environ.get("DATA_DIR", "data")); UP = DATA / "uploads"; BK = DATA / "backups"
for d in (DATA, UP, BK): d.mkdir(parents=True, exist_ok=True)
DB = DATA / "ekip2.db"
st.set_page_config(page_title="Ekip Alanı", page_icon="⚡", layout="wide")

# ---------- Modern CSS ----------
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background: #0b1120; color: #e2e8f0; }
.block-container { padding-top: 1.2rem; max-width: 1280px; }

/* Sidebar */
[data-testid="stSidebar"] { background: #0f172a; border-right: 1px solid #1e293b; }
[data-testid="stSidebar"] .stButton>button { border-radius: 10px; }

/* Hero */
.hero {
  background: linear-gradient(135deg, #1e1b4b 0%, #0f172a 50%, #134e4a 100%);
  border: 1px solid #334155; border-radius: 18px; padding: 20px 26px;
  margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center;
  box-shadow: 0 12px 32px rgba(0,0,0,0.35);
}
.hero h1 { margin: 0; font-size: 1.6rem; font-weight: 700; color: #f8fafc; letter-spacing: -0.02em; }
.hero p { margin: 4px 0 0; color: #94a3b8; font-size: 0.92rem; }
.badge {
  background: rgba(45, 212, 191, 0.14); color: #2dd4bf; border: 1px solid rgba(45, 212, 191, 0.3);
  padding: 6px 12px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
}

/* Stat Cards */
.stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
.stat-card {
  background: #111827; border: 1px solid #1e293b; border-radius: 14px; padding: 14px 16px;
  transition: border-color .2s, transform .2s;
}
.stat-card:hover { border-color: #38bdf8; transform: translateY(-2px); }
.stat-label { font-size: 0.78rem; color: #94a3b8; text-transform: uppercase; letter-spacing: .04em; }
.stat-val { font-size: 1.45rem; font-weight: 700; color: #f8fafc; margin-top: 2px; }

/* Tabs */
[data-testid="stTabs"] button[role="tab"] {
  background: transparent; color: #94a3b8; border-radius: 10px 10px 0 0;
  padding: 10px 16px; font-weight: 500; transition: .2s;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
  color: #38bdf8; background: rgba(56, 189, 248, 0.08);
}

/* Chat Bubbles */
.chat-wrap { display: flex; flex-direction: column; gap: 10px; padding: 6px 4px; }
.msg-row { display: flex; align-items: flex-end; gap: 8px; width: 100%; }
.msg-row.mine { justify-content: flex-end; }
.msg-row.other { justify-content: flex-start; }
.avatar {
  width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center;
  justify-content: center; font-weight: 700; font-size: 0.82rem; color: #0b1120; flex-shrink: 0;
}
.bubble {
  max-width: 72%; padding: 10px 14px; border-radius: 16px; line-height: 1.45;
  font-size: 0.94rem; word-wrap: break-word; white-space: pre-wrap; position: relative;
}
.bubble.mine {
  background: linear-gradient(135deg, #0284c7, #0d9488); color: #f8fafc;
  border-bottom-right-radius: 4px; box-shadow: 0 4px 14px rgba(2, 132, 199, 0.25);
}
.bubble.other {
  background: #1e293b; color: #e2e8f0; border: 1px solid #334155;
  border-bottom-left-radius: 4px;
}
.msg-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 4px; }
.msg-user { font-size: 0.78rem; font-weight: 700; letter-spacing: .01em; }
.msg-time { font-size: 0.7rem; opacity: 0.68; }

/* Cards & Buttons */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: #111827; border: 1px solid #1e293b !important; border-radius: 14px !important;
  transition: border-color .2s, transform .2s;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover { border-color: #334155 !important; }
.stButton>button, .stDownloadButton>button, .stFormSubmitButton>button {
  border-radius: 10px; font-weight: 500; transition: .18s;
}
.prio-high { color: #f87171; font-weight: 600; font-size: 0.78rem; }
.prio-mid  { color: #fbbf24; font-weight: 600; font-size: 0.78rem; }
.prio-low  { color: #34d399; font-weight: 600; font-size: 0.78rem; }

@media (max-width: 768px) {
  .stats-grid { grid-template-columns: repeat(2, 1fr); }
  .bubble { max-width: 88%; }
}
</style>""", unsafe_allow_html=True)

# ---------- Veritabanı ----------
def conn():
    c = sqlite3.connect(DB, timeout=15); c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA foreign_keys=ON"); return c

def q(sql, a=(), one=False, w=False):
    c = conn()
    try:
        cur = c.execute(sql, a)
        if w: c.commit(); return cur.lastrowid
        r = cur.fetchall(); return (r[0] if r else None) if one else r
    finally: c.close()

@st.cache_resource
def init():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT UNIQUE COLLATE NOCASE,pw TEXT,salt TEXT,created REAL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid INTEGER,expires REAL);
    CREATE TABLE IF NOT EXISTS groups(id INTEGER PRIMARY KEY,name TEXT,code TEXT UNIQUE,owner INTEGER,created REAL);
    CREATE TABLE IF NOT EXISTS members(gid INTEGER,uid INTEGER,PRIMARY KEY(gid,uid));
    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,gid INTEGER,uid INTEGER,text TEXT,ts REAL);
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,gid INTEGER,title TEXT,due TEXT,status TEXT DEFAULT 'todo',assignee INTEGER,uid INTEGER,ts REAL,priority TEXT DEFAULT 'mid');
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,gid INTEGER,title TEXT,body TEXT,uid INTEGER,ts REAL);
    CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY,gid INTEGER,name TEXT,path TEXT,size INTEGER,uid INTEGER,ts REAL);
    CREATE TABLE IF NOT EXISTS polls(id INTEGER PRIMARY KEY,gid INTEGER,question TEXT,uid INTEGER,ts REAL);
    CREATE TABLE IF NOT EXISTS poll_options(id INTEGER PRIMARY KEY,pid INTEGER,text TEXT);
    CREATE TABLE IF NOT EXISTS poll_votes(pid INTEGER,uid INTEGER,oid INTEGER,PRIMARY KEY(pid,uid));
    """)
    try: c.execute("ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'mid'")
    except sqlite3.OperationalError: pass
    c.commit(); c.close()
    day = BK / f"ekip-{date.today().isoformat()}.db"
    if DB.exists() and not day.exists():
        shutil.copy2(DB, day)
        for old in sorted(BK.glob("ekip-*.db"))[:-7]: old.unlink()
    return True
init()

# ---------- Yardımcılar & Hesap ----------
PALETTE = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#2dd4bf", "#818cf8"]
def ucolor(uid): return PALETTE[uid % len(PALETTE)]
def hp(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()

def register(n, p):
    n = n.strip()
    if len(n) < 2 or len(p) < 6: return "Ad en az 2, şifre en az 6 karakter olmalı."
    if q("SELECT 1 FROM users WHERE name=?", (n,), one=True): return "Bu kullanıcı adı alınmış."
    s = secrets.token_hex(16); q("INSERT INTO users(name,pw,salt,created) VALUES(?,?,?,?)", (n, hp(p, s), s, time.time()), w=True)

def login(n, p):
    u = q("SELECT * FROM users WHERE name=?", (n.strip(),), one=True)
    if not u or not hmac.compare_digest(u["pw"], hp(p, u["salt"])): return None
    t = secrets.token_urlsafe(24); q("INSERT INTO sessions VALUES(?,?,?)", (t, u["id"], time.time() + 30 * 86400), w=True); return u["id"], t

def me_():
    if "uid" not in st.session_state and (t := st.query_params.get("t")):
        s = q("SELECT * FROM sessions WHERE token=? AND expires>?", (t, time.time()), one=True)
        if s: st.session_state.update(uid=s["uid"], tok=t)
    return q("SELECT * FROM users WHERE id=?", (st.session_state["uid"],), one=True) if "uid" in st.session_state else None

def uname(i): r = q("SELECT name FROM users WHERE id=?", (i,), one=True); return r["name"] if r else "?"
def fmt(t): return datetime.fromtimestamp(t).strftime("%d.%m %H:%M")
def fmt_time(t): return datetime.fromtimestamp(t).strftime("%H:%M")
def hero(title, sub, badge=""):
    b = f'<span class="badge">{html.escape(badge)}</span>' if badge else ""
    st.markdown(f'<div class="hero"><div><h1>{html.escape(title)}</h1><p>{html.escape(sub)}</p></div>{b}</div>', unsafe_allow_html=True)

def invite_link(code):
    try: host = st.context.headers.get("host", "")
    except Exception: host = ""
    if not host: return f"?davet={code}"
    proto = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
    return f"{proto}://{host}/?davet={code}"

# ---------- Giriş / Kayıt ----------
me = me_()
if not me:
    hero("⚡ Ekip Alanı", "Sohbet, görevler, anketler, notlar ve dosyalar — hepsi tek yerde.")
    if inv := st.query_params.get("davet"):
        g_inv = q("SELECT name FROM groups WHERE code=?", (inv.strip().upper(),), one=True)
        if g_inv:
            st.info(f"📩 **{g_inv['name']}** grubuna davet edildin! Otomatik katılmak için giriş yap veya kayıt ol.")
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        a, b = st.tabs(["🔑 Giriş yap", "✨ Kayıt ol"])
        with a, st.form("li"):
            n = st.text_input("Kullanıcı adı"); p = st.text_input("Şifre", type="password")
            if st.form_submit_button("Giriş Yap", type="primary", use_container_width=True):
                r = login(n, p)
                if r: st.session_state.update(uid=r[0], tok=r[1]); st.query_params["t"] = r[1]; st.rerun()
                else: st.error("Kullanıcı adı veya şifre hatalı.")
        with b, st.form("re"):
            n = st.text_input("Kullanıcı adı", key="rn"); p = st.text_input("Şifre (en az 6 karakter)", type="password", key="rp")
            if st.form_submit_button("Hesap Oluştur", type="primary", use_container_width=True):
                e = register(n, p)
                if e: st.error(e)
                else:
                    r = login(n, p); st.session_state.update(uid=r[0], tok=r[1]); st.query_params["t"] = r[1]; st.rerun()
    st.stop()

# ---------- Davet linki ile otomatik katılım ----------
if inv := st.query_params.get("davet"):
    g_inv = q("SELECT * FROM groups WHERE code=?", (inv.strip().upper(),), one=True)
    st.query_params.pop("davet", None)
    if g_inv:
        q("INSERT OR IGNORE INTO members VALUES(?,?)", (g_inv["id"], me["id"]), w=True)
        st.query_params["g"] = str(g_inv["id"])
        st.toast(f"🎉 '{g_inv['name']}' grubuna katıldın!")
    else:
        st.toast("⚠️ Davet linki geçersiz.")

# ---------- Kenar Çubuğu ----------
groups = q("SELECT g.* FROM groups g JOIN members m ON m.gid=g.id WHERE m.uid=? ORDER BY g.name", (me["id"],))
with st.sidebar:
    st.markdown(f"### 👤 {me['name']}")
    if st.button("🚪 Çıkış yap", use_container_width=True):
        q("DELETE FROM sessions WHERE token=?", (st.session_state.get("tok"),), w=True)
        st.session_state.clear(); st.query_params.clear(); st.rerun()
    st.divider()
    ids = [g["id"] for g in groups]
    if ids:
        want = int(st.query_params.get("g", 0) or 0)
        idx = ids.index(want) if want in ids else 0
        gid = st.selectbox("📂 Aktif Grup", ids, index=idx, format_func=lambda i: next(g["name"] for g in groups if g["id"] == i))
        st.query_params["g"] = str(gid)
    else: gid = None
    with st.expander("➕ Yeni grup kur", expanded=not ids):
        with st.form("ng", clear_on_submit=True):
            gn = st.text_input("Grup adı")
            if st.form_submit_button("Kur", type="primary", use_container_width=True) and gn.strip():
                new = q("INSERT INTO groups(name,code,owner,created) VALUES(?,?,?,?)", (gn.strip(), secrets.token_hex(3).upper(), me["id"], time.time()), w=True)
                q("INSERT INTO members VALUES(?,?)", (new, me["id"]), w=True); st.query_params["g"] = str(new); st.rerun()
    with st.expander("🔗 Koda katıl"):
        with st.form("jg", clear_on_submit=True):
            cd = st.text_input("Grup kodu")
            if st.form_submit_button("Katıl", use_container_width=True):
                g = q("SELECT * FROM groups WHERE code=?", (cd.strip().upper(),), one=True)
                if g: q("INSERT OR IGNORE INTO members VALUES(?,?)", (g["id"], me["id"]), w=True); st.query_params["g"] = str(g["id"]); st.rerun()
                else: st.error("Kod bulunamadı.")

if gid is None:
    hero("⚡ Hoş geldin!", "Soldan yeni bir grup kur veya arkadaşından aldığın davet linki/koduyla katıl."); st.stop()

G = next(g for g in groups if g["id"] == gid)
cnt_mem = q("SELECT COUNT(*) c FROM members WHERE gid=?", (gid,), one=True)["c"]
cnt_msg = q("SELECT COUNT(*) c FROM messages WHERE gid=?", (gid,), one=True)["c"]
cnt_tsk = q("SELECT COUNT(*) c FROM tasks WHERE gid=? AND status!='done'", (gid,), one=True)["c"]
cnt_fil = q("SELECT COUNT(*) c FROM files WHERE gid=?", (gid,), one=True)["c"]

hero(f"⚡ {G['name']}", f"Grup Kodu: {G['code']}", f"{cnt_mem} Üye")
st.markdown(f"""
<div class="stats-grid">
  <div class="stat-card"><div class="stat-label">💬 Mesajlar</div><div class="stat-val">{cnt_msg}</div></div>
  <div class="stat-card"><div class="stat-label">📋 Açık Görevler</div><div class="stat-val">{cnt_tsk}</div></div>
  <div class="stat-card"><div class="stat-label">📎 Dosyalar</div><div class="stat-val">{cnt_fil}</div></div>
  <div class="stat-card"><div class="stat-label">👥 Üyeler</div><div class="stat-val">{cnt_mem}</div></div>
</div>""", unsafe_allow_html=True)

def rr(): st.rerun()
tabs = st.tabs(["💬 Sohbet", "✅ Plan", "📊 Anketler", "📝 Notlar", "📎 Dosyalar", "👥 Üyeler & Davet"])

# ---------- 1. SOHBET ----------
with tabs[0]:
    sc1, sc2 = st.columns([4, 1])
    search_q = sc1.text_input("Mesajlarda ara…", placeholder="🔍 Sohbette ara…", label_visibility="collapsed", key=f"sq{gid}")
    @st.fragment(run_every=3)
    def chat_view(sq_text):
        box = st.container(height=480, border=True)
        if sq_text.strip():
            ms = q("SELECT * FROM messages WHERE gid=? AND text LIKE ? ORDER BY id DESC LIMIT 100", (gid, f"%{sq_text.strip()}%"))
            ms = list(reversed(ms))
        else:
            ms = q("SELECT * FROM (SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 200) ORDER BY id", (gid,))
        with box:
            if not ms:
                st.caption("Henüz mesaj yok. İlk mesajı sen yaz 👋")
                return
            blocks = ['<div class="chat-wrap">']
            for m in ms:
                mine = m["uid"] == me["id"]
                name = uname(m["uid"])
                col = ucolor(m["uid"])
                init_ch = html.escape(name[0].upper()) if name else "?"
                safe_txt = html.escape(m["text"])
                safe_name = html.escape(name)
                t_str = fmt_time(m["ts"])
                if mine:
                    blocks.append(f'''
                    <div class="msg-row mine">
                      <div class="bubble mine">
                        <div class="msg-head"><span class="msg-user" style="color:#e0f2fe">{safe_name} (Sen)</span><span class="msg-time">{t_str}</span></div>
                        <div>{safe_txt}</div>
                      </div>
                    </div>''')
                else:
                    blocks.append(f'''
                    <div class="msg-row other">
                      <div class="avatar" style="background:{col}">{init_ch}</div>
                      <div class="bubble other">
                        <div class="msg-head"><span class="msg-user" style="color:{col}">{safe_name}</span><span class="msg-time">{t_str}</span></div>
                        <div>{safe_txt}</div>
                      </div>
                    </div>''')
            blocks.append("</div>")
            st.markdown("".join(blocks), unsafe_allow_html=True)

    chat_view(search_q)
    if (m := st.chat_input("Mesaj yaz…", key=f"ci{gid}")) and m.strip():
        q("INSERT INTO messages(gid,uid,text,ts) VALUES(?,?,?,?)", (gid, me["id"], m.strip(), time.time()), w=True); rr()

    with st.expander("🗑 Son mesajları yönet"):
        my_ms = q("SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 10", (gid,))
        for mm in my_ms:
            if mm["uid"] == me["id"] or G["owner"] == me["id"]:
                mc = st.columns([6, 1])
                mc[0].caption(f"**{uname(mm['uid'])}** ({fmt(mm['ts'])}): {mm['text'][:80]}")
                if mc[1].button("Sil", key=f"dm{mm['id']}"):
                    q("DELETE FROM messages WHERE id=?", (mm["id"],), w=True); rr()

# ---------- 2. PLAN (KANBAN) ----------
COLS = [("todo", "📋 Yapılacak"), ("doing", "🔨 Sürüyor"), ("done", "✅ Bitti")]
PRIOS = {"high": ("🔴 Yüksek", "prio-high"), "mid": ("🟡 Orta", "prio-mid"), "low": ("🟢 Düşük", "prio-low")}
with tabs[1]:
    all_t = q("SELECT status FROM tasks WHERE gid=?", (gid,))
    if all_t:
        done_c = sum(1 for x in all_t if x["status"] == "done")
        st.progress(done_c / len(all_t), text=f"İlerleme: {done_c}/{len(all_t)} görev tamamlandı (%{int(done_c*100/len(all_t))})")
    mem = [r["uid"] for r in q("SELECT uid FROM members WHERE gid=?", (gid,))]
    with st.form("nt", clear_on_submit=True):
        c = st.columns([3, 1.5, 1.5, 1.5, 1])
        ti = c[0].text_input("g", placeholder="Yeni görev…", label_visibility="collapsed")
        du = c[1].date_input("t", value=None, label_visibility="collapsed")
        wh = c[2].selectbox("k", [None] + mem, format_func=lambda i: "Atanmadı" if i is None else uname(i), label_visibility="collapsed")
        pr = c[3].selectbox("p", ["mid", "high", "low"], format_func=lambda k: PRIOS[k][0], label_visibility="collapsed")
        if c[4].form_submit_button("Ekle", type="primary", use_container_width=True) and ti.strip():
            q("INSERT INTO tasks(gid,title,due,assignee,uid,ts,priority) VALUES(?,?,?,?,?,?,?)", (gid, ti.strip(), du.isoformat() if du else "", wh, me["id"], time.time(), pr), w=True); rr()
    cols = st.columns(3); today = date.today().isoformat()
    for i, (k, lab) in enumerate(COLS):
        ts = q("SELECT * FROM tasks WHERE gid=? AND status=? ORDER BY due='',due", (gid, k))
        with cols[i]:
            st.markdown(f"#### {lab} ({len(ts)})")
            for t in ts:
                p_key = t["priority"] if t["priority"] in PRIOS else "mid"
                with st.container(border=True):
                    st.markdown(f"**{t['title']}**  \n<span class='{PRIOS[p_key][1]}'>{PRIOS[p_key][0]}</span>", unsafe_allow_html=True)
                    meta = ([("🔴 " if t["due"] < today and k != "done" else "📅 ") + t["due"]] if t["due"] else []) + (["👤 " + uname(t["assignee"])] if t["assignee"] else [])
                    if meta: st.caption(" · ".join(meta))
                    b = st.columns(3)
                    if i > 0 and b[0].button("←", key=f"l{t['id']}", use_container_width=True): q("UPDATE tasks SET status=? WHERE id=?", (COLS[i-1][0], t["id"]), w=True); rr()
                    if i < 2 and b[1].button("→", key=f"r{t['id']}", use_container_width=True): q("UPDATE tasks SET status=? WHERE id=?", (COLS[i+1][0], t["id"]), w=True); rr()
                    if b[2].button("🗑", key=f"d{t['id']}", use_container_width=True): q("DELETE FROM tasks WHERE id=?", (t["id"],), w=True); rr()

# ---------- 3. ANKETLER ----------
with tabs[2]:
    with st.expander("➕ Yeni Anket Oluştur"):
        with st.form("np", clear_on_submit=True):
            pq = st.text_input("Soru", placeholder="Örn: Hafta sonu ne yapalım?")
            po = st.text_area("Seçenekler (her satıra bir seçenek)", placeholder="Sinema\nKafe\nOyun gecesi")
            if st.form_submit_button("Anketi Başlat", type="primary"):
                opts = [x.strip() for x in po.splitlines() if x.strip()]
                if pq.strip() and len(opts) >= 2:
                    pid = q("INSERT INTO polls(gid,question,uid,ts) VALUES(?,?,?,?)", (gid, pq.strip(), me["id"], time.time()), w=True)
                    for o in opts: q("INSERT INTO poll_options(pid,text) VALUES(?,?)", (pid, o), w=True)
                    rr()
                else: st.error("En az bir soru ve 2 seçenek girmelisin.")
    polls = q("SELECT * FROM polls WHERE gid=? ORDER BY id DESC", (gid,))
    if not polls: st.info("Henüz anket yok. Yukarıdan ilk anketi oluşturabilirsin.")
    for p in polls:
        with st.container(border=True):
            pc1, pc2 = st.columns([6, 1])
            pc1.markdown(f"### 📊 {p['question']}")
            pc1.caption(f"Oluşturan: {uname(p['uid'])} · {fmt(p['ts'])}")
            if (p["uid"] == me["id"] or G["owner"] == me["id"]) and pc2.button("🗑 Sil", key=f"dp{p['id']}"):
                q("DELETE FROM poll_votes WHERE pid=?", (p["id"],), w=True)
                q("DELETE FROM poll_options WHERE pid=?", (p["id"],), w=True)
                q("DELETE FROM polls WHERE id=?", (p["id"],), w=True); rr()
            opts = q("SELECT * FROM poll_options WHERE pid=?", (p["id"],))
            votes = q("SELECT * FROM poll_votes WHERE pid=?", (p["id"],))
            my_v = next((v["oid"] for v in votes if v["uid"] == me["id"]), None)
            total_v = len(votes)
            for o in opts:
                oc = sum(1 for v in votes if v["oid"] == o["id"])
                pct = int(oc * 100 / total_v) if total_v else 0
                c_btn, c_bar = st.columns([2, 5])
                lbl = f"✅ {o['text']}" if my_v == o["id"] else o["text"]
                if c_btn.button(lbl, key=f"vo{o['id']}", use_container_width=True, type="primary" if my_v == o["id"] else "secondary"):
                    q("INSERT OR REPLACE INTO poll_votes(pid,uid,oid) VALUES(?,?,?)", (p["id"], me["id"], o["id"]), w=True); rr()
                c_bar.progress(pct / 100, text=f"{oc} oy (%{pct})")

# ---------- 4. NOTLAR ----------
with tabs[3]:
    notes = q("SELECT * FROM notes WHERE gid=? ORDER BY ts DESC", (gid,)); L, R = st.columns([1, 3]); sk = f"note{gid}"
    with L:
        if st.button("➕ Yeni not", use_container_width=True, type="primary"):
            st.session_state[sk] = q("INSERT INTO notes(gid,title,body,uid,ts) VALUES(?,?,?,?,?)", (gid, "Yeni not", "", me["id"], time.time()), w=True); rr()
        for n in notes:
            if st.button(n["title"] or "Adsız", key=f"n{n['id']}", use_container_width=True, type="primary" if st.session_state.get(sk) == n["id"] else "secondary"):
                st.session_state[sk] = n["id"]; rr()
    with R:
        n = q("SELECT * FROM notes WHERE id=? AND gid=?", (st.session_state.get(sk), gid), one=True)
        if not n: st.info("Soldan bir not seç veya yeni oluştur.")
        else:
            mode = st.radio("Mod", ["✏️ Düzenle", "👁️ Önizle"], horizontal=True, label_visibility="collapsed", key=f"nm{n['id']}")
            if mode == "👁️ Önizle":
                with st.container(border=True):
                    st.markdown(f"## {n['title']}")
                    st.markdown(n["body"] or "*İçerik boş.*")
            else:
                with st.form(f"f{n['id']}"):
                    ti = st.text_input("Başlık", n["title"]); bo = st.text_area("İçerik (Markdown)", n["body"], height=340); c = st.columns(2)
                    if c[0].form_submit_button("💾 Kaydet", type="primary", use_container_width=True): q("UPDATE notes SET title=?,body=?,uid=?,ts=? WHERE id=?", (ti, bo, me["id"], time.time(), n["id"]), w=True); rr()
                    if c[1].form_submit_button("🗑 Sil", use_container_width=True): q("DELETE FROM notes WHERE id=?", (n["id"],), w=True); st.session_state.pop(sk, None); rr()
            st.caption(f"Son düzenleyen: {uname(n['uid'])} · {fmt(n['ts'])}")

# ---------- 5. DOSYALAR ----------
with tabs[4]:
    uk = f"uk{gid}{st.session_state.get('upn', 0)}"
    up = st.file_uploader("Dosya yükle", accept_multiple_files=True, key=uk)
    if up and st.button("⬆ Yükle", type="primary"):
        for f in up:
            sn = f"{uuid.uuid4().hex}_{Path(f.name).name}"
            with open(UP / sn, "wb") as o: shutil.copyfileobj(f, o, 1 << 20)
            q("INSERT INTO files(gid,name,path,size,uid,ts) VALUES(?,?,?,?,?,?)", (gid, f.name, sn, f.size, me["id"], time.time()), w=True)
        st.session_state["upn"] = st.session_state.get("upn", 0) + 1; rr()
    for f in q("SELECT * FROM files WHERE gid=? ORDER BY ts DESC", (gid,)):
        p = UP / f["path"]
        with st.container(border=True):
            c = st.columns([5, 2, 1, 1])
            c[0].markdown(f"📄 **{f['name']}**  \n<small>{uname(f['uid'])} · {fmt(f['ts'])}</small>", unsafe_allow_html=True)
            c[1].caption(f"{f['size']/1048576:.1f} MB" if f["size"] > 1048576 else f"{max(1, f['size']//1024)} KB")
            if p.exists(): c[2].download_button("⬇", p.open("rb"), file_name=f["name"], key=f"dl{f['id']}", use_container_width=True)
            if (f["uid"] == me["id"] or G["owner"] == me["id"]) and c[3].button("🗑", key=f"fd{f['id']}", use_container_width=True):
                p.unlink(missing_ok=True); q("DELETE FROM files WHERE id=?", (f["id"],), w=True); rr()

# ---------- 6. ÜYELER & DAVET ----------
with tabs[5]:
    with st.container(border=True):
        st.markdown("**🔗 Davet Linki** (sağ üstteki ikondan kopyalayıp arkadaşlarına atabilirsin):")
        st.code(invite_link(G["code"]), language=None)
        st.caption(f"Alternatif olarak grup kodu: `{G['code']}`")
    st.markdown("#### 👥 Grup Üyeleri")
    for r in q("SELECT u.id,u.name FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name", (gid,)):
        n = sum(q(f"SELECT COUNT(*) c FROM {t} WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"] for t in ("messages", "tasks", "notes", "files"))
        with st.container(border=True):
            c = st.columns([6, 1])
            c[0].markdown(f"{'👑' if r['id'] == G['owner'] else '👤'} **{r['name']}** — {n} katkı")
            if G["owner"] == me["id"] and r["id"] != me["id"] and c[1].button("Çıkar", key=f"k{r['id']}", use_container_width=True):
                q("DELETE FROM members WHERE gid=? AND uid=?", (gid, r["id"]), w=True); rr()
