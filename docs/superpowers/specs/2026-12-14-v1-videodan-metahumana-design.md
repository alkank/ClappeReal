# V1 · Videodan MetaHuman'a hareket aktarımı — kısa tasarım

**Amaç** — ClappeReal bir ürün: oyun geliştiricileri, 3B animatörler ve bağımsız film yapımcıları için videoyu düzenlenebilir bir Unreal sahnesine dönüştürecek. V1 yalnızca şunu kanıtlıyor: 3–5 saniyelik bir videodaki tek kişinin vücut hareketi, elle kemik eşleştirmeden hazır bir MetaHuman'a aktarılıp kaynak videoyla yan yana oynatılabiliyor.

**Hedefler** — Video seçmekten MetaHuman'ın oynamasına kadar her şey tek komutla yapılabilmeli. Yön, sıra, zamanlama ve ayak teması [ilk prototip](../../ilk-prototip.md) dokümanındaki kontrol tablosunu geçmeli.

**Kapsam dışı** — Yüz ve mimik, karakter benzerliği, kıyafet, mekân, kamera ve ışık eşleştirme (V2–V3), web platformu ve birden fazla kişi.

**Başarısızlık sayılacak durumlar** — Animasyon ancak elle temizlenerek kullanılabiliyorsa, ya da hat yalnızca tek bir özel klipte çalışıyorsa.

**Kısıtlar** — Windows, RTX 3060 Laptop (6 GB VRAM), Unreal Engine 5.9.0, Epic'in ücretsiz MetaHuman Animator Markerless Motion Capture eklentisi.

## Değerlendirilen yaklaşımlar

| Yaklaşım | Artısı | Eksisi |
| --- | --- | --- |
| **A · Her şey Unreal 5.9 içinde (seçildi)** | Model eğitimi ve kemik eşleştirme yok. Python'la otomatikleştirilebiliyor. İleride doğrudan Unreal eklentisine dönüşür. | Epic eklentisine bağımlı. 6 GB VRAM'in yetip yetmediği henüz bilinmiyor. |
| B · Unreal dışında kendi hattımız (GVHMR gibi bir modelle FBX üretmek) | Unreal'dan bağımsız, ileride web sunucusunda çalışabilir. | Kurulumu ağır, aktarma ayarı bize kalıyor, kalitesi muhtemelen düşük. |
| C · Bulut servisi (DeepMotion, Rokoko gibi) | En hızlı yol. | Ücret ve dışa bağımlılık getiriyor, ürünü farklılaştırmıyor. |

A'yı seçtik. B, web platformu aşamasında Unreal'ı sunucuda çalıştırmak zor gelirse yeniden açılacak.

## Tasarım

1. **Unreal projesi** — `unreal/ClappeRealV1` içinde boş bir 5.9 projesi oluşturulur. Markerless Motion Capture ve Python Editor Script eklentileri açılır, projeye hazır bir MetaHuman eklenir.
2. **Tek komutluk Python betiği** (`unreal/ClappeRealV1/Content/Python/clappereal_v1.py`) sırasıyla şunları yapar:
   1. Videoyu MetaHuman Animator'a alır.
   2. Markerless işlemeyi çalıştırır.
   3. Çıkan vücut animasyonunu MetaHuman'a uygular.
   4. Bir Level Sequence oluşturur: MetaHuman'ın yanında kaynak video bir düzlem üzerinde, aynı zaman çizgisinde oynar.
3. **Test klibi** — Kişi önce kısa süre hareketsiz durur, sonra sağ kolunu kaldırır, yana bir adım atar ve kolunu indirir. Klip `/local/` altında durur ve git'e girmez.

## Araştırma notları (14 Aralık 2026)

Kaynaklar: Epic MetaHuman belgeleri (mono video, Python betikleri, donanım ve çekim kuralları) ve MetaHuman 5.9 duyurusu.

- **Gereken eklentiler:** MetaHuman Animator, MetaHuman Animator Markerless Motion Capture (Fab), Capture Manager ve Live Link Hub. Markerless eklentisi deneysel ve yalnızca Windows'ta çalışıyor.
- **Editördeki akış:**
  1. Live Link Hub'daki Capture Manager'da *Mono Video Ingest* ile video içeri alınır; sonuç bir Capture Data varlığıdır (`/Game/CaptureManager/Imports`).
  2. Bir *MetaHuman Performance* varlığı oluşturulur. Ayarlar: Body Tracking açık, Facial Tracking kapalı, Head Movement Mode: Disable. Ardından **Process** çalıştırılır.
  3. **Export Animation** → *Existing Skeleton* seçilir ve hedef olarak MetaHuman gösterilir. Sonuç doğrudan MetaHuman iskeletine uygun bir Animation Sequence olur; ayrıca retarget gerekmez.
  4. Level Sequence içinde MetaHuman'ın Body izine bu animasyon eklenir ve ControlRig izi silinir.
- **Python:** Epic, 5.9'da her adımın Python ile çalıştırılabildiğini söylüyor. Ancak belgelerde vücut işleme için betik ya da sınıf adı yok. Eklentiyle gelen örnekler şunlar: `process_performance.py`, `export_performance.py`, `process_audio_performance.py`. Çalıştırma biçimi: `UnrealEditor.exe Proje.uproject -ExecutePythonScript="betik.py --capture-data-package-path /Game/..."`. Gerçek API adları, kurulumdan sonra eklenti klasörü ve `unreal` modülü incelenerek bulunacak.
- **Donanım riski:** Epic en az RTX 3070 / 8 GB VRAM ile 16 çekirdek / 32 GB RAM öneriyor. Bu makinede RTX 3060 Laptop / 6 GB VRAM, i7-12700H (14 çekirdek) ve 16 GB RAM var. Kısa klipler bellek ihtiyacını düşürür, ama ilk denemede doğrulanmalı. Yetmezse B yaklaşımı yeniden değerlendirilir.
- **Çekim kuralları:**
  - **Görüntü:** HD ya da 4K, 60 fps, H.264 (CRF 18 veya daha iyi, HD için yaklaşık 25 Mbps).
  - **Kadraj:** Kişi baştan ayağa ve kenarlardan pay kalacak şekilde görünür, kamera düz açıdan ve orta yükseklikte durur.
  - **Kamera:** Sabit (tripod).
  - **Işık:** Eşit ve yumuşak; sert gölge ya da arkadan ışık olmamalı.
  - **Kıyafet:** Vücudu saran ya da sade giysiler, zeminle aynı renk olmamalı.
  - **Kişi sayısı:** Tek kişi, önünü kapatan bir şey olmadan.
  - Topluluktan bir not: Capture Data'nın fps değeri 0 görünürse elle düzeltilmeli.

## Uygulama sırasında netleşecekler

- Python API'sindeki çağrıların tam adları: netleşti, bkz. [API notları](../../api-notlari.md).
- Animasyonun hangi biçimde kaydedileceği (Animation Sequence ya da Sequencer kaydı).
- 6 GB VRAM yetmezse işlemeyi bölmek ya da çözünürlüğü düşürmek.
