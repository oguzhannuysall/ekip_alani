# 📌 Ekip Çalışma Alanı

Arkadaş grupları için sohbet + plan panosu + notlar + dosya paylaşımı. Streamlit ve SQLite ile yazıldı, hiçbir dış servise bağlı değildir.

## Özellikler
- Kayıt ol / giriş yap, **çoklu grup** (her grubun kendi kodu var, kodla katılınır; veriler gruplar arası ayrı)
- Sohbet (3 saniyede bir kendini yeniler)
- Plan panosu: Yapılacak / Sürüyor / Bitti, son tarih ve kişi atama
- Notlar (Markdown)
- Dosya paylaşımı (varsayılan sınır 2 GB, `.streamlit/config.toml` içinden değişir; gerçek sınır RAM ve disk)
- Üyeler sayfası

## Çalıştırma
```bash
pip install -r requirements.txt
./baslat.sh        # Linux/Mac
baslat.bat         # Windows (çift tıkla)
```
Aynı ağdaki arkadaşlar `http://BILGISAYAR_IP:8501` adresinden girer.

## Her yerden erişim (ücretsiz)
Evdeki bilgisayarda çalıştırıp **Cloudflare Tunnel** (`cloudflared tunnel --url http://localhost:8501`) veya **Tailscale** ile dışarı açabilirsin. Bilgisayar açık olduğu sürece erişilir. Kalıcı çözüm için ileride küçük bir sunucu (VPS) kiralanabilir.

## Veriler ve yedek
Günlük otomatik yedek `data/backups/` içine alınır (son 7 gün). Her şey `data/` klasöründedir (`ekip.db` + `uploads/`). Yedeklemek için klasörü kopyalaman yeter.

## Bilinen sınırlar (v1)
- Sohbet gerçek zamanlı değil, kısa aralıklarla yenilenir.
- Oturum anahtarı adres çubuğunda (`?t=...`) durur; adresi başkalarına gönderme. HTTPS kullan.
- Şifre sıfırlama yok (yönetici veritabanından silebilir).
- Bildirim yok.

## Geliştirme fikirleri
Bildirimler, mesajlara dosya/görev ekleme, yönetici paneli, birden fazla proje/grup, Google Drive bağlantısı, WebSocket ile canlı sohbet.
Katkı için: depoyu çatallayın, `app.py` içindeki bölümler (`chat`, `plan`, `notes`, `files`) ayrı fonksiyonlardır, değişiklik yapıp pull request açın.
