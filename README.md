# aXet Chat (Masaüstü GUI)

Klasik yapay zeka sohbet ekranı görünümünde, **doğrudan yerel `axet-code` CLI
oturumunuza bağlanan** masaüstü uygulaması. API anahtarı, base URL girmenize
gerek yoktur — bilgisayarınızda zaten `axet-code login` ile açtığınız Okta SSO
oturumunu kullanır.

## Nasıl çalışır

Uygulama, arka planda `axet-code run --verbose "<mesaj>"` komutunu çalıştırır
(aynı CLI'nin sizin de terminalden kullandığınız hâli). Bu sayede:

- Ayrıca bir API anahtarı/token girmenize gerek kalmaz
- `axet-code models` komutuyla kullanılabilir modeller **otomatik** olarak
  Ayarlar penceresindeki listbox'a (combobox) doldurulur
- Kimlik doğrulama tamamen `axet-code` CLI'nin kendi Okta SSO oturumuna aittir

## Özellikler

- ChatGPT benzeri sohbet ekranı (kullanıcı/asistan balonları)
- Konuşma geçmişi her istekte otomatik olarak transcript şeklinde CLI'ye
  gönderilir (çok turlu sohbet desteği)
- İşlem sürerken ekranda sadece **"Düşünüyor..."** animasyonu görünür
- **"Detay Gör"** butonuna basınca CLI'nin `--verbose` çalıştırma günlükleri
  (oturum id, adımlar) açılır
- İşlem bitince asıl cevap sohbet ekranına yazılır
- **Ayarlar penceresi sadece üstteki "Ayarlar" butonuna basınca açılır**
  (uygulama açılışında otomatik popup çıkmaz; CLI bulunamazsa sohbet
  ekranında bir uyarı balonu gösterilir)

## Ayarlar penceresi

- **axet-code.exe yolu**: otomatik tespit edilir (`PATH` veya
  `%LOCALAPPDATA%\axet-code\bin\axet-code.exe`), gerekirse "Gözat" ile değiştirilir
- **Model / Küçük model**: açılışta `axet-code models` çalıştırılır ve
  sonuçlar otomatik olarak combobox'a doldurulur; "Yenile" ile tekrar
  listelenebilir. Claude modelleri her zaman listenin **en üstünde**,
  okunaklı adlarıyla gösterilir ("Claude Sonnet 5", "Claude Sonnet 4.6",
  "Claude Haiku 4.5"), ardından GPT modelleri gelir. Kutuya yazı yazarak
  (örn. "claude" veya "sonnet") filtreleme yapılabilir.
- **Çalışma dizini (opsiyonel)**: CLI'nin hangi proje dizininde çalışacağı
- **Ek talimat (opsiyonel)**: her isteğe otomatik eklenecek sistem talimatı

Ayarlar `%APPDATA%\AxetChatGUI\config.json` içine kaydedilir.

## Önemli sınırlama: "düşünme adımları"

`axet-code run` (non-interactive mod), modelin ham "reasoning/thinking"
token akışını metin olarak dışa vermiyor — sadece nihai cevabı ve isteğe
bağlı `--verbose` çalıştırma günlüklerini (oturum bilgisi, zamanlama, audit
log) verir. Bu yüzden **"Detay Gör"** panelinde gördüğünüz içerik modelin
literal düşünce zinciri değil, CLI'nin çalıştırma/işlem günlükleridir. "Model
düşünürken adım adım yazmasın, sadece 'Düşünüyor...' göstersin" isteği tam
olarak karşılanıyor; detay panelindeki içerik ise en yakın mevcut analog
olan işlem günlükleridir.

## Değişiklik onayı (agent doğrudan dosya yazmaz)

`axet-code run` komutu kendi başına hiçbir onay istemez, verdiği izinle
doğrudan dosya yazar/siler. Bu GUI bunu şu şekilde güvenli hale getirir:

1. Her istekte, gerçek proje klasörünüzün **geçici bir kopyası (sandbox)**
   oluşturulur
2. `axet-code run` bu kopya üzerinde çalıştırılır — **gerçek dosyalarınıza
   asla doğrudan dokunulmaz**
3. Çalışma bitince kopya ile orijinal klasör karşılaştırılır (eklenen,
   değiştirilen, silinen dosyalar tespit edilir)
4. Değişiklik varsa, sohbet balonunun altında turuncu bir
   **"📁 N dosya değişikliği bekliyor — İncele ve Onayla"** butonu belirir
5. Butona basınca açılan pencerede her dosyanın **unified diff**'i (eklenen/
   silinen satırlar, yeni dosya içeriği) görülebilir
6. **"Onayla ve Uygula"** derseniz değişiklikler gerçek klasöre kopyalanır;
   **"Reddet"** derseniz hiçbir şey değişmez, geçici kopya silinir

Çok büyük projelerde (varsayılan sınır: 3000 dosya) kopyalama maliyeti
yüksek olacağından bu adım otomatik olarak atlanır ve sohbet ekranında bir
bilgi notu gösterilir; bu durumda `axet-code` doğrudan gerçek klasörde
çalışır (CLI'nin varsayılan davranışı).

## Sol panel: Dosya Yöneticisi (VSCode benzeri)

Pencerenin solunda her zaman görünen bir dosya ağacı paneli vardır:

- **Proje Dizini** kutusunda agent'ın hangi klasörde çalıştığı gösterilir
  ("Değiştir" ile başka bir klasöre geçilebilir — Ayarlar'daki "Çalışma
  dizini" ile senkronizedir)
- Başlık satırındaki **📄+ / 📁+ / ⟳** butonları veya sağ tık menüsü ile:
  - Yeni dosya / yeni klasör oluşturma
  - Yeniden adlandırma (F2 / çift tık gibi in-place düzenleme)
  - Silme (onay istenir, dosya/klasör fark etmez)
  - Yenileme
- **Sürükle-bırak** ile dosya/klasörler ağaç içinde taşınabilir (VSCode'daki
  gibi, `QFileSystemModel`'in yerel taşıma desteğiyle)
- Bir dosyaya **çift tıklanınca** orta paneldeki sekmeli görüntüleyicide açılır
- Bir değişiklik onaylandığında ağaç otomatik yenilenir, değişen dosyalar
  vurgulanır ve açık sekmeleri varsa otomatik yeniden yüklenir

## Orta panel: Sekmeli Dosya Görüntüleyici (VSCode benzeri tab'lar)

Dosya ağacında çift tıklanan her dosya, üstte bir **sekme (tab)** olarak
açılır — aynı anda birden fazla dosya açık tutulabilir, sekmeler arasında
geçiş yapılabilir, "×" ile kapatılabilir. Desteklenen görüntüleme türleri:

- **Metin dosyaları** (`.py`, `.js`, `.json`, `.md`, log dosyaları vb.) —
  **doğrudan düzenlenebilir**. Sekme üstünde "Kaydet (Ctrl+S)" butonu vardır;
  değişiklik yapıldığında sekme başlığında `●` işareti ve alt bardaki durum
  "Kaydedilmemiş değişiklikler" olarak görünür. `Ctrl+S` veya butonla kaydedince
  değişiklik doğrudan diske yazılır. Sekmeyi kaydetmeden kapatmaya çalışırsanız
  Kaydet/Vazgeç/İptal seçenekleri sorulur. (5 MB üzeri dosyalar salt okunur
  açılır, kaydetme devre dışı kalır.)
- **Resimler** (`.png`, `.jpg`, `.jpeg`, `.bmp`, `.gif`, `.webp`, `.ico`) —
  gerçek boyutunda, kaydırılabilir görüntü
- **SVG** — vektör olarak render edilir
- **PDF** — sayfa sayfa, genişliğe sığdırılmış PDF görüntüleyici
  (`QtPdf`/`QtPdfWidgets`)
- Tanınamayan/ikili dosyalarda "önizlenemiyor" uyarısı gösterilir

Varsayılan çalışma dizini `%USERPROFILE%\AxetChatWorkspace` olarak otomatik
oluşturulur; Ayarlar'dan veya sol paneldeki "Değiştir" butonundan
kalıcı olarak farklı bir proje klasörü seçilebilir.

## Bilinen bir CLI kısıtı (otomatik olarak yönetiliyor)

Kurulu `axet-code` sürümünde `run -m <model>` bayrağı bir hata (panic) ile
çöküyor. Uygulama bunu otomatik olarak algılar: seçili modelle çalıştırma
başarısız olursa, sessizce varsayılan modelle tekrar dener ve
"Detay Gör" panelinde bir uyarı satırı gösterir. Model seçimi CLI
güncellendiğinde otomatik olarak düzgün çalışmaya başlayacaktır.

## Kurulum (geliştirme / test)

```bash
pip install -r requirements.txt
python main.py
```

`axet-code` sisteminizde kurulu ve `axet-code login` ile oturum açılmış
olmalıdır. Uygulama açılışında CLI bulunamazsa sohbet ekranında bir uyarı
balonu gösterilir; Ayarlar'dan yolu düzeltebilirsiniz.

## Kurulum paketi (Setup.exe) oluşturma (Windows)

```bat
build_setup.bat
```

Bu script sırasıyla:

1. Bağımlılıkları kurar (`pip install -r requirements.txt`, `pyinstaller`)
2. `python -m PyInstaller` ile `dist\AxetChat.exe` üretir
3. Inno Setup derleyicisini (`ISCC.exe`) arar; sistemde yoksa otomatik indirir
   ve **yönetici hakkı gerektirmeyen** kullanıcıya özel modda (`/CURRENTUSER`)
   sessizce kurar
4. `installer.iss` betiğini derleyip **`Output\AxetChatSetup.exe`** kurulum
   paketini oluşturur

`Output\AxetChatSetup.exe` dosyası kullanıcılara dağıtılacak tek dosyadır.
Çalıştırıldığında:

- Program dosyalarını `Program Files\aXet Chat` içine kurar
- Başlat Menüsü kısayolu ekler
- İsteğe bağlı **masaüstü kısayolu** oluşturur (kurulum sırasında sorulur)
- Kurulum sonunda uygulamayı otomatik başlatabilir
- Denetim Masası → Program Ekle/Kaldır üzerinden düzgün kaldırma sağlar

Kurulum arayüzü Türkçe'dir (`installer.iss` → `[Languages]`).

### Notlar

- `installer.iss` dosyasını Inno Setup IDE ile de açıp özelleştirebilirsiniz
  (ikon, sürüm numarası, yayıncı adı vb. `#define` satırlarında).

## Dosya yapısı

- `main.py` — uygulama giriş noktası
- `main_window.py` — ana pencere: sol dosya paneli + orta tab görüntüleyici +
  sohbet akışının bağlanması
- `chat_widgets.py` — mesaj balonları, "düşünüyor" göstergesi, detay paneli
  ve "değişiklik bekliyor/uygulandı/reddedildi" butonu
- `file_panel.py` — sol taraftaki VSCode benzeri proje dizini ağacı: yeni
  dosya/klasör, yeniden adlandırma, silme, sürükle-bırak taşıma, sağ tık menüsü
- `viewer_tabs.py` — orta paneldeki sekmeli dosya görüntüleyici (metin,
  resim, SVG, PDF)
- `file_ops.py` — sandbox oluşturma/temizleme, önce/sonra kıyaslama (snapshot
  diff), unified diff üretimi, onaylanan değişikliklerin gerçek klasöre
  uygulanması, dosya türü tespiti
- `change_review_dialog.py` — "İncele ve Onayla" penceresi (dosya listesi +
  diff görünümü + Onayla/Reddet)
- `workers.py` — `axet-code run`/`axet-code models` komutlarını arka planda
  çalıştıran `QThread`'ler; her çalıştırmayı sandbox'ta yapıp değişiklikleri
  tespit eder, model listesi + `-m` bayrağı için otomatik fallback içerir
- `settings_dialog.py` — CLI yolu, model/küçük model (otomatik doldurulan,
  Claude öncelikli combobox), çalışma dizini ve ek talimat ayarları
- `config.py` — ayarların diske kaydedilmesi/okunması, CLI yolu ve varsayılan
  çalışma dizini otomatik tespiti
- `installer.iss` — Inno Setup kurulum betiği
- `build_setup.bat` — exe derleme + kurulum paketi (Setup.exe) oluşturma
