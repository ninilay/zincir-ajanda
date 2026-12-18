# ⛓️ Zincir · Ajanda — Nasıl çalışır?

Bu belge uygulamanın arka planda nasıl çalıştığını, her özelliğin kurallarını ve veri dosyasının yapısını anlatır.
Kodu değiştirmek ya da kendine uyarlamak isteyenler için yazıldı. Kurulum için [README](../README.md)'ye bak.

---

## 1. Mimari

```
 [Masaüstü simgesi]
        │  çift tık
        ▼
 pythonw.exe zincir_ajanda.pyw
        │
        ├─► 1) Yerel sunucu açar:  http://127.0.0.1:51791
        │       (yalnızca bu bilgisayardan erişilebilir)
        │
        ├─► 2) Microsoft Edge'i "uygulama modunda" açar
        │       (adres çubuğu yok, ayrı bir pencere gibi görünür;
        │        kendine ait bir profil klasörü kullanır)
        │
        └─► 3) Pencere kapanınca sunucuyu da kapatır
```

**Neden böyle?** Tek başına bir HTML dosyası veriyi tarayıcının deposunda (`localStorage`) tutar. Tarayıcı geçmişi temizlenince ya da başka bir tarayıcıda açılınca veri görünmez olur.
Masaüstü sürümünde veri **bir dosyada** durur; tarayıcıda yapılan hiçbir temizlik ona dokunmaz.

Aynı `index.html` iki modda çalışır:

| Mod | Ne zaman | Veri |
|---|---|---|
| **Dosya modu** | Sayfa `127.0.0.1` / `localhost` üzerinden açıldığında ve `/api/data` yanıt verdiğinde | `veri/veri.json` (sağ üstte "💾 Bilgisayarına kaydedildi") |
| **Tarayıcı modu** | Başka her adreste (ör. GitHub Pages) ya da sunucu yokken | `localStorage` → `zincir-ajanda-v1` (sağ üstte "🌐 Tarayıcıda saklanıyor") |

### Sunucunun adresleri

| Adres | Ne yapar |
|---|---|
| `GET /` | Arayüzü (`index.html`) verir |
| `GET /api/data` | `veri.json` içeriğini okur (bozuksa yedekten kurtarır, bkz. 2. bölüm) |
| `POST /api/data` | Yeni veriyi `veri.json`'a yazar |
| `POST /api/ping` | "Pencere hâlâ açık" sinyali (10 saniyede bir) |
| `POST /api/reminder` | Akşam hatırlatıcısını kurar, saatini değiştirir ya da kaldırır |

### Komut satırı seçenekleri

| Komut | Ne yapar |
|---|---|
| `python zincir_ajanda.pyw --kisayol` | Masaüstüne ve Başlat menüsüne "Zincir Ajanda" kısayolu ekler |
| `python zincir_ajanda.pyw --hatirlatici 21:00` | Hatırlatma görevini o saate kurar |
| `python zincir_ajanda.pyw --hatirlatici kapat` | Hatırlatma görevini kaldırır |
| `pythonw hatirlatici.pyw --test` | Hatırlatma penceresini kontrol yapmadan gösterir |

---

## 2. Verinin güvenliği

- **Anında kayıt:** Her değişiklikten ~0,25 saniye sonra dosyaya yazılır. Pencere kapanırken bekleyen bir kayıt varsa `sendBeacon` ile gönderilir. Kayıt başarısız olursa sağ üstte kırmızı **"⚠️ Kaydedilemedi"** çıkar.
- **Yarım yazma yok:** Önce `veri.tmp` dosyasına yazılır, sonra `os.replace` ile asıl dosyanın yerine konur.
- **Sunucu tarafı kontrol:** Gelen veri bir JSON nesnesi değilse ya da `habits` listesi yoksa yazılmaz.
- **Günlük yedek:** Her günün ilk kaydından önce mevcut dosyanın kopyası `veri/yedekler/veri-YYYY-AA-GG.json` olarak alınır. Son **30** yedek saklanır.
- **Bozuk dosya kurtarma:** `veri.json` okunamazsa silinmez, `veri.bozuk-<tarih-saat>.json` olarak kenara ayrılır ve en yeni sağlam yedek geri yüklenir.
- **Okurken doğrulama:** Arayüz, dosyadan ya da tarayıcıdan okunan her alanı denetler (`normalize`). Tarihi `YYYY-AA-GG` olmayan kayıtlar atlanır, bilinmeyen öncelik ve duygular ayıklanır, sayılar sınırlanır, eksik alanlar varsayılanla doldurulur.
- **Kendini kapatma:** Edge penceresi kapanınca sunucu da kapanır. Edge pencereyi başka bir sürece devrettiyse, sayfadan **3 dakika** sinyal gelmediğinde kapanır.

**Yedekten geri dönmek:** Uygulamayı kapat → `veri/yedekler` içinden istediğin günü kopyala → `veri` klasörüne `veri.json` adıyla yapıştır → uygulamayı aç.

---

## 3. Özellikler ve kuralları

### 3.1 ⛓️ Zincirler

Her alışkanlık bir kart:

- **Seri (büyük sayı):** Kaç gündür zinciri kırmadığın. Yanında 🏆 en iyi seri, ⛓️ toplam halka, 🛡️ kalkan sayısı.
- **14 günlük zincir çizimi:** Halkalar sırayla önden ve yandan görünür. Takılanlar renkli, eksikler kesik çizgili, kalkanla korunanlar buz mavisi. Bugünün halkası takılana kadar yanıp söner.
- **Son 7 gün kutuları:** Bir güne tıklayınca işaretlenir ya da işaret kalkar.
- **Ana düğme:** Seçili gün için çalışır ("Halkayı tak", "Dün halkasını tak"…). Gelecek günlerde kapalıdır.
- **✎ Düzenle:** Ad, simge ve renk değiştirilir; zincir buradan silinir.

**Seri nasıl sayılır?**
- Bugünün halkası henüz takılmadıysa seri **dünden geriye** sayılır; gün bitene kadar zincir kırılmış sayılmaz.
- Arada boş bir gün varsa seri orada biter.
- Kalkanla korunan gün seriyi **kırmaz ama seriye eklenmez**.

**Geçmiş bir günü işaretlemenin 3 yolu:**
1. Üstteki **"🌙 Dünü unutmuş olabilir misin?"** şeridi (o gün oluşturulan zincirler burada görünmez).
2. Kartlardaki son 7 gün kutuları.
3. Takvimden bir gün seçmek; bütün düğmeler o gün için çalışır. "↩ Bugüne dön" ile geri dönülür.

**Kilometre taşları:** 3, 7, 14, 21, 30, 50, 75 ve 100. günlerde özel mesaj ve konfeti.

### 3.2 🛡️ Kalkanlar

- Seri **7'nin katlarına** ulaştığında +1 kalkan. En fazla **3** birikir.
- Aynı seri için kalkan bir kez verilir (`awarded`), halkayı çıkarıp yeniden takarak kalkan biriktirilemez.
- Uygulama açılırken ve gece yarısı geçince: dün boş kalmışsa, öncesinde bir serin varsa ve kalkanın yetiyorsa boşluk otomatik korunur. Arka arkaya birkaç boş gün varsa kalkan sayısı yettiği sürece hepsi korunur.
- Korunan güne sonradan halka takarsan kalkan geri gelir.

### 3.3 🏅 Seviye ve XP

| Eylem | XP |
|---|---|
| Her takılan halka | 10 |
| Her biten görev | 5 |
| Gün sonu defteri dolu her gün | 15 |
| Her kusursuz gün (tüm zincirler tamam) | 20 |

- XP kayıtlı bir sayı değil, her seferinde verilerden yeniden hesaplanır; bir şeyi geri alırsan XP de düşer.
- Seviye L için gereken XP: `60 × L × (L − 1)` → 2. seviye 120, 3. seviye 360, 4. seviye 720…
- Unvanlar: Kıvılcım → Çırak → Çırak Demirci → Kalfa → Usta Kalfa → Demirci → Usta Demirci → Zincir Ustası → Ateşin Efendisi → Örs Bilgesi → Efsane.

### 3.4 📏 Zincir uzunluğu ve istatistikler

- Her halka **5 cm**. Toplam uzunluk karşılaştırılır: cetvel (30 cm), kedi (50 cm), 1 metre, insan boyu (1,8 m), kapı (2,5 m), zürafa (5,5 m), otobüs (12 m), mavi balina (30 m), futbol sahası (100 m).
- **Bugünkü ilerleme halkası:** Bugünün görevleri ve zincirlerinden yüzde kaçının bittiği.

### 3.5 📅 Takvim ve 🔥 18 haftalık harita

- **Takvim:** Bir güne tıklayınca bütün uygulama o güne geçer. Mor nokta = görev, turuncu nokta = gün sonu yazılmış, yeşil çerçeve = kusursuz gün.
- **Isı haritası:** Son 18 hafta; o gün zincirlerin ne kadarını tamamladıysan kare o kadar koyu, hepsini tamamladığın günler altın sarısı.

### 3.6 📝 Ajanda

- Görevlerde isteğe bağlı **saat** ve **öncelik**: 🌿 Rahat, ☀️ Normal, 🔥 Önemli.
- Bugünün bitmeyen görevinde **"→ Yarın"**, geçmiş bir günün bitmeyen görevinde **"↪ Bugüne taşı"**.
- **🎯 Günün odağı:** Her gün için tek satırlık bir hedef.
- **📌 Dünkü kendinden not:** Önceki günün defterine "yarınki kendime not" yazdıysan ajandanın başında görünür.

### 3.7 🌙 Gün sonu defteri

- **9 duygu**, birden fazla seçilebilir. İlk seçilen **ana duygudur**, anı küresinin ana rengini belirler.

  | Duygu | Renk | | Duygu | Renk |
  |---|---|---|---|---|
  | 😊 Mutlu | sarı | | 😴 Yorgun | gri |
  | 😌 Huzurlu | yeşil | | 😰 Kaygılı | turkuaz |
  | 🤩 Heyecanlı | turuncu | | 😢 Üzgün | mavi |
  | 🥰 Sevgi dolu | pembe | | 😤 Kızgın | kırmızı |
  | 😎 Gururlu | lila | | | |

- **🌟 Altın anı:** Küresi kavanozda altın halkalı görünür.
- **Bugün yaptıklarım:** O gün takılan halkalar ve biten görevler otomatik etiket olur; planda olmayanları da yazabilirsin.
- **✨ En güzel an** ve **🌱 Yarınki kendime not**.
- Saat 18:00'den sonra defter boşsa kart mor bir çerçeveyle parlar.

### 3.8 🔔 Akşam hatırlatıcısı (yalnızca Windows uygulamasında)

- Defter kartındaki **🔔 Akşam hatırlatıcısı** satırından açılıp kapatılır, saati değiştirilir. Varsayılan: açık, 21:00.
- Windows Görev Zamanlayıcı'daki `ZincirAjanda Hatirlatici` görevi her akşam `hatirlatici.pyw`'yi çalıştırır; **uygulama kapalıyken de** çalışır.
- Uygulama her açıldığında görev ayarlarla eşitlenir: ilk açılışta kurulur, klasör taşındıysa yolu düzeltilir.
- Pencere yalnızca bugün **eksik halka** varsa ya da **defter boşsa** çıkar. Düğmeler: **Uygulamayı aç**, **30 dk sonra** (yeniden kontrol eder), **✕**.
- Bilgisayar o saatte kapalıysa aynı gün gece yarısına kadar açıldığında hatırlatır.

### 3.9 🫙 Anı Kavanozu

- Duygu seçilen ya da defteri doldurulan her gün bir küre olur; birden fazla duygu varsa küre ilk 3 rengin karışımıdır.
- Her ayın ayrı kavanozu var (‹ › ile gezilir).
- **Küreye dokununca:** kıvılcımlar saçılır, anı kartı açılır ve **bütün uygulama o güne geçer**.
- Ayın en sık 5 duygusu renkli çubuklarla gösterilir; kavanozun arkasındaki ışık ayın baskın duygusunun rengini alır.

### 3.10 Diğer

- **Tema:** ☀️ / 🌙 düğmesiyle koyu ↔ açık krem.
- **Motivasyon sözleri:** Başlıktaki söze tıklayınca yenisi gelir.
- **Gece yarısı:** Uygulama açık kalsa bile dakikada bir tarih kontrol edilir.

---

## 4. Veri dosyasının yapısı (`veri.json`)

```jsonc
{
  "theme": "dark",                         // "dark" ya da "light"
  "habits": [
    {
      "id": "a1b2c3d4",
      "name": "Kitap oku",
      "emoji": "📚",
      "color": "#b69cff",
      "days":    { "2026-01-05": true },   // halka takılan günler
      "frozen":  { },                       // kalkanla korunan günler
      "freezes": 1,                         // elindeki kalkan (0–3)
      "awarded": { },                       // kalkan verilmiş seriler
      "created": "2026-01-01"               // oluşturulma günü
    }
  ],
  "tasks": [
    { "id": "…", "date": "2026-01-05", "text": "Market alışverişi", "time": "18:30", "prio": "mid", "done": false }
  ],                                        // prio: "low" | "mid" | "high"
  "focus":    { "2026-01-05": "Sakin ama kararlı bir gün." },
  "settings": { "reminder": { "enabled": true, "time": "21:00" } },
  "journal": {
    "2026-01-05": {
      "emotions": ["mutlu", "huzurlu"],     // ilk eleman = ana duygu
      "golden": false,
      "items": [ { "id": "…", "text": "Projeye 2 saat odaklandım", "time": "18:40" } ],
      "best": "Sabah kahvesini balkonda içtim.",
      "tomorrow": "Erken kalk."
    }
  }
}
```

Tarihler her zaman `YIL-AY-GÜN` biçiminde ve bilgisayarın **yerel saatine** göre tutulur.
Duygu kimlikleri: `mutlu`, `huzurlu`, `heyecanli`, `sevgi`, `gururlu`, `yorgun`, `kaygili`, `uzgun`, `kizgin`.

---

## 5. Sorun giderme

| Sorun | Çözüm |
|---|---|
| Simgeye tıklıyorum, hiçbir şey açılmıyor | Birkaç saniye bekle. Açılmazsa Görev Yöneticisi'nde `pythonw.exe` varsa kapatıp tekrar dene. Hata mesajını görmek için `python zincir_ajanda.pyw` ile konsoldan aç. |
| Sağ üstte "⚠️ Kaydedilemedi" | Pencereyi kapatıp uygulamayı yeniden aç. |
| Sağ üstte "🌐 Tarayıcıda saklanıyor" | `index.html` doğrudan açılmış; bu modda veri dosyaya yazılmaz. Uygulamayı kısayoldan ya da `zincir_ajanda.pyw` ile aç. |
| Güncellemeden sonra yeni özellik görünmüyor | Pencereyi kapatıp yeniden aç. Eski sürümün açık penceresi yeni alanları tanımayabilir, açık bırakma. |
| Klasörü taşıdım, kısayol çalışmıyor | `python zincir_ajanda.pyw --kisayol` komutunu yeni klasörde tekrar çalıştır. |
| Hatırlatma gelmiyor | Anahtarın açık olduğunu kontrol et. Halkalar takılı ve defter doluysa hatırlatma bilerek gelmez. Görevi yeniden kurmak için `--hatirlatici 21:00`. |
| Yanlışlıkla bir şey sildim | 2. bölümdeki "Yedekten geri dönmek" adımlarını uygula. |
