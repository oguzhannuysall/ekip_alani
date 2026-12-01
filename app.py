"""Ekip Çalışma Alanı v2 - gruplar, sohbet, plan, notlar, dosyalar. Streamlit + SQLite, dış servis yok."""
import hashlib, hmac, os, secrets, shutil, sqlite3, time, uuid
from datetime import date, datetime
from pathlib import Path
import streamlit as st

DATA = Path(os.environ.get("DATA_DIR", "data")); UP = DATA / "uploads"; BK = DATA / "backups"
for d in (DATA, UP, BK): d.mkdir(parents=True, exist_ok=True)
DB = DATA / "ekip2.db"
st.set_page_config(page_title="Ekip Alanı", page_icon="📌", layout="wide")

st.markdown("""<style>
@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes glow{0%,100%{background-position:0 50%}50%{background-position:100% 50%}}
.block-container{padding-top:1.4rem;animation:up .5s ease both}
.hero{background:linear-gradient(120deg,#0f766e,#2563eb,#7c3aed,#0f766e);background-size:300% 300%;animation:glow 12s ease infinite;
 border-radius:18px;padding:18px 24px;margin-bottom:14px;color:#fff;box-shadow:0 10px 30px #0006}
.hero h1{margin:0;font-size:1.7rem;color:#fff}.hero p{margin:2px 0 0;opacity:.85}
[data-testid="stTabs"] [role="tabpanel"]{animation:up .45s ease both}
button[role="tab"]{transition:.2s;border-radius:10px 10px 0 0}button[role="tab"]:hover{background:#2dd4bf22}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px!important;transition:transform .2s,box-shadow .2s,border-color .2s}
[data-testid="stVerticalBlockBorderWrapper"]:hover{transform:translateY(-2px);box-shadow:0 8px 22px #0007;border-color:#2dd4bf88!important}
.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button{border-radius:10px;transition:.18s}
.stButton>button:hover,.stFormSubmitButton>button:hover{transform:translateY(-1px);box-shadow:0 4px 14px #2dd4bf44}
[data-testid="stChatMessage"]{border-radius:14px;animation:up .3s ease both;background:#16213a}
[data-testid="stSidebar"]{border-right:1px solid #1e2a44}
</style>""", unsafe_allow_html=True)

# ---------- veritabanı ----------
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
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,gid INTEGER,title TEXT,due TEXT,status TEXT DEFAULT 'todo',assignee INTEGER,uid INTEGER,ts REAL);
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,gid INTEGER,title TEXT,body TEXT,uid INTEGER,ts REAL);
    CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY,gid INTEGER,name TEXT,path TEXT,size INTEGER,uid INTEGER,ts REAL);
    """); c.commit(); c.close()
    # günlük otomatik yedek (son 7)
    day = BK / f"ekip-{date.today().isoformat()}.db"
    if DB.exists() and not day.exists():
        shutil.copy2(DB, day)
        for old in sorted(BK.glob("ekip-*.db"))[:-7]: old.unlink()
    return True
init()

# ---------- hesap ----------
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
def hero(sub): st.markdown(f'<div class="hero"><h1>📌 Ekip Alanı</h1><p>{sub}</p></div>', unsafe_allow_html=True)

def invite_link(code):
    try:
        host = st.context.headers.get("host", "")
    except Exception:
        host = ""
    if not host:
        return f"?davet={code}"
    proto = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
    return f"{proto}://{host}/?davet={code}"

me = me_()
if not me:
    hero("Birlikte planla, yaz, paylaş.")
    if inv := st.query_params.get("davet"):
        g_inv = q("SELECT name FROM groups WHERE code=?", (inv.strip().upper(),), one=True)
        if g_inv:
            st.info(f"📩 **{g_inv['name']}** grubuna davet edildin! Otomatik katılmak için giriş yap veya kayıt ol.")
    a, b = st.tabs(["🔑 Giriş yap", "✨ Kayıt ol"])
    with a, st.form("li"):
        n = st.text_input("Kullanıcı adı"); p = st.text_input("Şifre", type="password")
        if st.form_submit_button("Giriş", type="primary", use_container_width=True):
            r = login(n, p)
            if r: st.session_state.update(uid=r[0], tok=r[1]); st.query_params["t"] = r[1]; st.rerun()
            else: st.error("Kullanıcı adı veya şifre hatalı.")
    with b, st.form("re"):
        n = st.text_input("Kullanıcı adı", key="rn"); p = st.text_input("Şifre (en az 6 karakter)", type="password", key="rp")
        if st.form_submit_button("Hesap oluştur", use_container_width=True):
            e = register(n, p)
            if e: st.error(e)
            else:
                r = login(n, p); st.session_state.update(uid=r[0], tok=r[1]); st.query_params["t"] = r[1]; st.rerun()
    st.stop()

# ---------- davet linki ile otomatik katılım ----------
if inv := st.query_params.get("davet"):
    g_inv = q("SELECT * FROM groups WHERE code=?", (inv.strip().upper(),), one=True)
    st.query_params.pop("davet", None)
    if g_inv:
        q("INSERT OR IGNORE INTO members VALUES(?,?)", (g_inv["id"], me["id"]), w=True)
        st.query_params["g"] = str(g_inv["id"])
        st.toast(f"🎉 '{g_inv['name']}' grubuna katıldın!")
    else:
        st.toast("⚠️ Davet linki geçersiz veya süresi dolmuş.")

# ---------- gruplar (kenar çubuğu) ----------
groups = q("SELECT g.* FROM groups g JOIN members m ON m.gid=g.id WHERE m.uid=? ORDER BY g.name", (me["id"],))
with st.sidebar:
    st.markdown(f"### 👤 {me['name']}")
    if st.button("Çıkış yap", use_container_width=True):
        q("DELETE FROM sessions WHERE token=?", (st.session_state.get("tok"),), w=True)
        st.session_state.clear(); st.query_params.clear(); st.rerun()
    st.divider()
    ids = [g["id"] for g in groups]
    if ids:
        want = int(st.query_params.get("g", 0) or 0)
        idx = ids.index(want) if want in ids else 0
        gid = st.selectbox("📂 Grubun", ids, index=idx, format_func=lambda i: next(g["name"] for g in groups if g["id"] == i))
        st.query_params["g"] = str(gid)
    else: gid = None
    with st.expander("➕ Yeni grup kur", expanded=not ids):
        with st.form("ng", clear_on_submit=True):
            gn = st.text_input("Grup adı")
            if st.form_submit_button("Kur") and gn.strip():
                new = q("INSERT INTO groups(name,code,owner,created) VALUES(?,?,?,?)", (gn.strip(), secrets.token_hex(3).upper(), me["id"], time.time()), w=True)
                q("INSERT INTO members VALUES(?,?)", (new, me["id"]), w=True); st.query_params["g"] = str(new); st.rerun()
    with st.expander("🔗 Koda katıl"):
        with st.form("jg", clear_on_submit=True):
            cd = st.text_input("Grup kodu")
            if st.form_submit_button("Katıl"):
                g = q("SELECT * FROM groups WHERE code=?", (cd.strip().upper(),), one=True)
                if g: q("INSERT OR IGNORE INTO members VALUES(?,?)", (g["id"], me["id"]), w=True); st.query_params["g"] = str(g["id"]); st.rerun()
                else: st.error("Kod bulunamadı.")

if gid is None:
    hero("Hoş geldin! Soldan bir grup kur veya arkadaşından aldığın kodla katıl."); st.stop()
G = next(g for g in groups if g["id"] == gid)
hero(f"{G['name']} · {q('SELECT COUNT(*) c FROM members WHERE gid=?', (gid,), one=True)['c']} üye")

# ---------- sohbet ----------
@st.fragment(run_every=3)
def chat_view():
    box = st.container(height=470)
    ms = q("SELECT * FROM (SELECT * FROM messages WHERE gid=? ORDER BY id DESC LIMIT 200) ORDER BY id", (gid,))
    with box:
        if not ms: st.caption("Henüz mesaj yok. İlk mesajı sen yaz 👋")
        for m in ms:
            mine = m["uid"] == me["id"]
            with st.chat_message("user" if mine else "assistant", avatar="🧑‍💻" if mine else "👤"):
                st.markdown(f"**{uname(m['uid'])}** · <small>{fmt(m['ts'])}</small>", unsafe_allow_html=True); st.text(m["text"])
COLS = [("todo", "📋 Yapılacak"), ("doing", "🔨 Sürüyor"), ("done", "✅ Bitti")]
def rr(): st.rerun()
tabs = st.tabs(["💬 Sohbet", "✅ Plan", "📝 Notlar", "📎 Dosyalar", "👥 Üyeler"])
with tabs[0]:
    chat_view()
    if (m := st.chat_input("Mesaj yaz…", key=f"ci{gid}")) and m.strip():
        q("INSERT INTO messages(gid,uid,text,ts) VALUES(?,?,?,?)", (gid, me["id"], m.strip(), time.time()), w=True); rr()

with tabs[1]:
    mem = [r["uid"] for r in q("SELECT uid FROM members WHERE gid=?", (gid,))]
    with st.form("nt", clear_on_submit=True):
        c = st.columns([3, 2, 2, 1])
        ti = c[0].text_input("g", placeholder="Yeni görev…", label_visibility="collapsed")
        du = c[1].date_input("t", value=None, label_visibility="collapsed")
        wh = c[2].selectbox("k", [None] + mem, format_func=lambda i: "Atanmadı" if i is None else uname(i), label_visibility="collapsed")
        if c[3].form_submit_button("Ekle", type="primary") and ti.strip():
            q("INSERT INTO tasks(gid,title,due,assignee,uid,ts) VALUES(?,?,?,?,?,?)", (gid, ti.strip(), du.isoformat() if du else "", wh, me["id"], time.time()), w=True); rr()
    cols = st.columns(3); today = date.today().isoformat()
    for i, (k, lab) in enumerate(COLS):
        ts = q("SELECT * FROM tasks WHERE gid=? AND status=? ORDER BY due='',due", (gid, k))
        with cols[i]:
            st.subheader(f"{lab} ({len(ts)})")
            for t in ts:
                with st.container(border=True):
                    st.markdown(f"**{t['title']}**")
                    meta = ([("🔴 " if t["due"] < today and k != "done" else "📅 ") + t["due"]] if t["due"] else []) + (["👤 " + uname(t["assignee"])] if t["assignee"] else [])
                    if meta: st.caption(" · ".join(meta))
                    b = st.columns(3)
                    if i > 0 and b[0].button("←", key=f"l{t['id']}"): q("UPDATE tasks SET status=? WHERE id=?", (COLS[i-1][0], t["id"]), w=True); rr()
                    if i < 2 and b[1].button("→", key=f"r{t['id']}"): q("UPDATE tasks SET status=? WHERE id=?", (COLS[i+1][0], t["id"]), w=True); rr()
                    if b[2].button("🗑", key=f"d{t['id']}"): q("DELETE FROM tasks WHERE id=?", (t["id"],), w=True); rr()

with tabs[2]:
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
            with st.form(f"f{n['id']}"):
                ti = st.text_input("Başlık", n["title"]); bo = st.text_area("İçerik (Markdown)", n["body"], height=360); c = st.columns(2)
                if c[0].form_submit_button("💾 Kaydet", type="primary"): q("UPDATE notes SET title=?,body=?,uid=?,ts=? WHERE id=?", (ti, bo, me["id"], time.time(), n["id"]), w=True); rr()
                if c[1].form_submit_button("🗑 Sil"): q("DELETE FROM notes WHERE id=?", (n["id"],), w=True); st.session_state.pop(sk, None); rr()
            st.caption(f"Son düzenleyen: {uname(n['uid'])} · {fmt(n['ts'])}")

with tabs[3]:
    uk = f"uk{gid}{st.session_state.get('upn', 0)}"
    up = st.file_uploader("Dosya yükle (büyük dosyalar desteklenir)", accept_multiple_files=True, key=uk)
    if up and st.button("⬆ Yükle", type="primary"):
        for f in up:
            sn = f"{uuid.uuid4().hex}_{Path(f.name).name}"
            with open(UP / sn, "wb") as o: shutil.copyfileobj(f, o, 1 << 20)
            q("INSERT INTO files(gid,name,path,size,uid,ts) VALUES(?,?,?,?,?,?)", (gid, f.name, sn, f.size, me["id"], time.time()), w=True)
        st.session_state["upn"] = st.session_state.get("upn", 0) + 1; rr()
    for f in q("SELECT * FROM files WHERE gid=? ORDER BY ts DESC", (gid,)):
        p = UP / f["path"]; c = st.columns([5, 2, 1, 1])
        c[0].markdown(f"📄 **{f['name']}**  \n<small>{uname(f['uid'])} · {fmt(f['ts'])}</small>", unsafe_allow_html=True)
        c[1].caption(f"{f['size']/1048576:.1f} MB" if f["size"] > 1048576 else f"{max(1, f['size']//1024)} KB")
        if p.exists(): c[2].download_button("⬇", p.open("rb"), file_name=f["name"], key=f"dl{f['id']}")
        if (f["uid"] == me["id"] or G["owner"] == me["id"]) and c[3].button("🗑", key=f"fd{f['id']}"):
            p.unlink(missing_ok=True); q("DELETE FROM files WHERE id=?", (f["id"],), w=True); rr()

with tabs[4]:
    st.markdown("**🔗 Davet linki** (sağ üstteki ikondan kopyalayıp arkadaşlarına atabilirsin):")
    st.code(invite_link(G["code"]), language=None)
    st.caption(f"Alternatif olarak grup kodu: `{G['code']}`")
    st.divider()
    for r in q("SELECT u.id,u.name FROM members m JOIN users u ON u.id=m.uid WHERE m.gid=? ORDER BY u.name", (gid,)):
        n = sum(q(f"SELECT COUNT(*) c FROM {t} WHERE gid=? AND uid=?", (gid, r["id"]), one=True)["c"] for t in ("messages", "tasks", "notes", "files"))
        c = st.columns([6, 1]); c[0].markdown(f"{'👑' if r['id'] == G['owner'] else '👤'} **{r['name']}** — {n} katkı")
        if G["owner"] == me["id"] and r["id"] != me["id"] and c[1].button("Çıkar", key=f"k{r['id']}"): q("DELETE FROM members WHERE gid=? AND uid=?", (gid, r["id"]), w=True); rr()
