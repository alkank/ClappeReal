# V1 · Videodan MetaHuman'a Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Amaç:** Tek bir komut, verilen videodan Markerless Motion Capture ile vücut animasyonu üretir, animasyonu bir MetaHuman'a uygular ve kaynak videoyla yan yana oynayan bir Level Sequence kurar.

**Mimari:** Unreal 5.9 projesi içinde, `Content/Python/clappereal/` altında küçük bir Python paketi. Adımlar ayrı modüllerde: video alma (ingest), işleme ve dışa aktarma, sahne kurma. Saf mantık (isimlendirme, argüman denetimi) `unreal` modülünden bağımsızdır ve motorun gömülü Python'uyla birim testinden geçer. Unreal'a dokunan adımlar test klibiyle uçtan uca doğrulanır.

**Teknoloji:** Unreal Engine 5.9.0, motorun gömülü Python 3'ü (sisteme ayrıca Python kurulmaz), MetaHuman Animator, MetaHuman Animator Markerless Motion Capture, Capture Manager / Live Link Hub, Sequencer.

**Spec:** `docs/superpowers/specs/2026-12-14-v1-videodan-metahumana-design.md`

## Global Constraints

- Unreal Engine 5.9.0, Windows, DirectX 12 (RHI varsayılanı).
- Kurulum yeri: `C:/Users/Alkan/Epic Games/UE_5.9`. Motorun Python'u: `Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe`.
- Proje: `unreal/ClappeRealV1/ClappeRealV1.uproject`. Python paketi: `unreal/ClappeRealV1/Content/Python/clappereal/`.
- İşleme ayarları: Body Tracking açık, Facial Tracking kapalı, Head Movement Mode `Disable`. Dışa aktarma: *Existing Skeleton*, hedef MetaHuman.
- Test videoları `local/` altında durur ve git'e girmez. Unreal'ın ürettiği klasörler (`Binaries`, `DerivedDataCache`, `Intermediate`, `Saved`) de git'e girmez.
- Yollar her yerde ileri eğik çizgiyle (`/`) yazılır.

## Review Focus

1. **Videonun fps değeri 0 ya da 29.97 okunuyor** → ingest sonrası fps doğrulanmalı. 0 ise videonun gerçek fps değeri elle yazılmalı ve bu durum açıkça loglanmalı (Görev 3 testi).
2. **Ekran kartı belleği (6 GB VRAM) yetmiyor** → işleme hatası yutulmamalı. Komut, "GPU belleği yetersiz olabilir, klibi kısaltın ya da çözünürlüğü düşürün" mesajıyla sıfırdan farklı bir çıkış koduyla bitmeli (Görev 4).
3. **Aynı video ikinci kez işleniyor** → varlık adları çakışmamalı. Her çalıştırma zaman damgalı yeni adlar üretmeli (Görev 2 testi).
4. **Video dosyası yok ya da uzantısı desteklenmiyor** → komut Unreal'a girmeden hızlıca ve anlaşılır bir hatayla durmalı (Görev 2 testi).
5. **Kişi kadrajdan çıkıyor ya da animasyon boş geliyor** → dışa aktarılan animasyonun kare sayısı 0 ise hata verilmeli, boş bir sahne kurulmamalı (Görev 4).

---

### Görev 1: Proje iskeleti ve API keşfi

**Dosyalar:**
- Oluştur: `unreal/ClappeRealV1/ClappeRealV1.uproject`, `unreal/ClappeRealV1/Config/DefaultEngine.ini`, `unreal/ClappeRealV1/Content/Python/discover_api.py`, `docs/api-notlari.md`
- Değiştir: `.gitignore` (`unreal/**/Content/__ExternalActors__` gibi motorun ürettiği klasörler)

**Arayüzler:**
- Üretir: Unreal'ı arka planda açan çalıştırma komutu. Sonraki tüm görevler bunu kullanır:
  `"<UE>/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "<repo>/unreal/ClappeRealV1/ClappeRealV1.uproject" -run=pythonscript -script="<betik> <argümanlar>" -unattended -nop4 -nosplash`
- Üretir: `docs/api-notlari.md`, yani gerçek sınıf ve fonksiyon adları. Görev 3–5 buradaki adları kullanır.

- [ ] **Adım 1:** `.uproject` dosyasını yaz. `EngineAssociation: "5.9"`. Açık eklentiler: `PythonScriptPlugin`, `EditorScriptingUtilities`, `MetaHumanAnimator`, `MetaHumanCharacter`, `CaptureManager` ve Markerless eklentisinin gerçek adı. Gerçek adlar `<UE>/Engine/Plugins/**/*.uplugin` ve `<UE>/Engine/Plugins/Marketplace/**/*.uplugin` içinden okunur; tahmin edilmez.
- [ ] **Adım 2:** `discover_api.py` betiğini yaz. Betik `dir(unreal)` içinden `Capture|Ingest|Performance|MetaHuman|Markerless|Body` geçen sınıfları ve bu sınıfların public metotlarını yazdırır. Ayrıca eklentilerin `Content/Python` klasörlerindeki `.py` ve `ReadMe.txt` dosyalarını listeler.
- [ ] **Adım 3:** Betiği yukarıdaki komutla çalıştır. Beklenen: çıkış kodu 0, çıktıda en az bir `MetaHumanPerformance` sınıfı ve Markerless eklentisinin "yüklendi" satırı.
- [ ] **Adım 4:** Bulunan ingest, process ve export çağrılarını örnek betiklerle (`process_performance.py`, `export_performance.py`) birlikte `docs/api-notlari.md` dosyasına yaz.
- [ ] **Adım 5:** Projeye hazır bir MetaHuman ekle: MetaHuman Creator'da bir hazır şablon seçilir, birleştirilir (assemble) ve `/Game/MetaHumans/<Ad>` altına kaydedilir. Bu adım editör arayüzü gerektirebilir. Gerekiyorsa kullanıcıyla birlikte yapılır ve yolu `docs/api-notlari.md` dosyasına not edilir.
- [ ] **Adım 6:** Commit: `git add -- unreal/ClappeRealV1 docs/api-notlari.md .gitignore && git commit -m "Unreal 5.9 proje iskeletini ve MetaHuman Animator API notlarını ekle"`

### Görev 2: Saf yardımcılar (argümanlar ve isimlendirme)

**Dosyalar:**
- Oluştur: `unreal/ClappeRealV1/Content/Python/clappereal/__init__.py`, `.../clappereal/naming.py`
- Test: `unreal/ClappeRealV1/Content/Python/tests/test_naming.py`

**Arayüzler:**
- Üretir: `validate_video(path: str) -> str`. Mutlak ve normalize edilmiş bir yol döndürür; dosya yoksa ya da uzantı `.mp4/.mov/.mkv/.avi` değilse `ValueError` fırlatır.
- Üretir: `run_names(video_path: str, now: datetime) -> RunNames`. `RunNames` bir dataclass: `take`, `capture_data`, `performance`, `animation`, `sequence`. Hepsi `/Game/ClappeReal/<stem>_<YYYYMMDD_HHMMSS>/` altında `CD_`, `PERF_`, `A_`, `LS_` önekli paket yollarıdır.

- [ ] **Adım 1:** Testleri yaz:
  - `test_missing_file_raises` → olmayan bir yol `ValueError` verir.
  - `test_bad_extension_raises` → `.txt` uzantısı `ValueError` verir.
  - `test_names_are_timestamped` → `run_names("C:/v/kol adim.mp4", datetime(2026,12,14,9,5,7)).animation == "/Game/ClappeReal/kol_adim_20261214_090507/A_kol_adim"`.
  - `test_two_runs_differ` → farklı `now` değerleri farklı `sequence` yolları üretir.
- [ ] **Adım 2:** Testleri çalıştır: `"<UE>/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe" -m unittest discover -s unreal/ClappeRealV1/Content/Python/tests`. Beklenen: modül bulunamadığı için FAIL.
- [ ] **Adım 3:** `naming.py` dosyasını uygula. Dosya adındaki boşluklar ve Unreal'ın kabul etmediği karakterler `_` ile değiştirilir.
- [ ] **Adım 4:** Testleri tekrar çalıştır. Beklenen: 4 test PASS.
- [ ] **Adım 5:** Commit: `git add -- unreal/ClappeRealV1/Content/Python && git commit -m "Çalıştırma isimlendirmesini ve video denetimini ekle"`

### Görev 3: Videoyu içeri alma (Capture Data)

**Dosyalar:**
- Oluştur: `unreal/ClappeRealV1/Content/Python/clappereal/ingest.py`
- Test: `unreal/ClappeRealV1/Content/Python/tests/test_ingest_fps.py`

**Arayüzler:**
- Tüketir: `RunNames` (Görev 2) ve `docs/api-notlari.md` içindeki ingest API'si (Görev 1).
- Üretir: `ingest_video(video_path: str, names: RunNames) -> str`. Capture Data varlığının paket yolunu döndürür.
- Üretir: `resolve_fps(reported: float, fallback: float) -> float`. Saf fonksiyondur: `reported` 0 ya da negatifse `fallback` döner ve uyarı loglanır.

- [ ] **Adım 1:** Testleri yaz:
  - `resolve_fps(0, 60) == 60`
  - `resolve_fps(29.97, 60) == 29.97`
  - `resolve_fps(-1, 30) == 30`
- [ ] **Adım 2:** Testleri çalıştır. Beklenen: FAIL.
- [ ] **Adım 3:** `resolve_fps` ve `ingest_video` fonksiyonlarını uygula. `ingest_video`, Görev 1'de bulunan Capture Manager / Mono Video Ingest Python çağrısıyla videoyu `names.capture_data` yoluna alır, ardından fps değerini `resolve_fps` ile düzeltir.
- [ ] **Adım 4:** Saf testleri çalıştır. Beklenen: PASS. Ardından `local/test-klip.mp4` ile `ingest_video` fonksiyonunu çalıştıran bir betik çalıştır. Beklenen: içerik tarayıcıda Capture Data varlığı oluşur ve fps 0'dan büyüktür.
- [ ] **Adım 5:** Commit.

### Görev 4: İşleme ve dışa aktarma

**Dosyalar:**
- Oluştur: `unreal/ClappeRealV1/Content/Python/clappereal/process.py`

**Arayüzler:**
- Tüketir: `ingest_video` sonucu (Görev 3) ve MetaHuman yolu (Görev 1, Adım 5).
- Üretir: `process_body(capture_data: str, metahuman: str, names: RunNames) -> str`. Animation Sequence varlığının paket yolunu döndürür.
- Üretir: `ClappeRealError(Exception)`. Kullanıcıya gösterilecek hatalar için kullanılır.

- [ ] **Adım 1:** `process_body` fonksiyonunu uygula. Adımları:
  1. `names.performance` yolunda bir MetaHuman Performance oluşturur ve ayarları Global Constraints'teki gibi yapar.
  2. İşlemeyi çalıştırır ve bitmesini bekler.
  3. *Existing Skeleton* seçeneğiyle hedef MetaHuman'a dışa aktarır.
  - İşleme başarısız olursa `ClappeRealError("İşleme başarısız; GPU belleği (6 GB) yetersiz olabilir. Klibi kısaltın ya da çözünürlüğü düşürün.")` fırlatır ve orijinal hata mesajını ekler.
  - Animasyonun kare sayısı 0 ise `ClappeRealError("Animasyon boş: kişi kadrajda görünmüyor olabilir.")` fırlatır.
- [ ] **Adım 2:** Test klibiyle çalıştır. Beklenen: `names.animation` yolunda kare sayısı 0'dan büyük bir Animation Sequence oluşur. İşleme süresini ve GPU belleği tepe değerini (`nvidia-smi` ile) `docs/api-notlari.md` dosyasına not et.
- [ ] **Adım 3:** Commit.

### Görev 5: Karşılaştırma sahnesi ve tek komut

**Dosyalar:**
- Oluştur: `unreal/ClappeRealV1/Content/Python/clappereal/sequence.py`, `unreal/ClappeRealV1/Content/Python/clappereal_v1.py`, `scripts/run-v1.ps1`
- Değiştir: `README.md` (çalıştırma bölümü), `docs/ilk-prototip.md` (Geliştirme durumu)

**Arayüzler:**
- Tüketir: `validate_video`, `run_names`, `ingest_video`, `process_body`, `ClappeRealError`.
- Üretir: `build_comparison_sequence(animation: str, video_path: str, metahuman: str, names: RunNames) -> str`. Level Sequence varlığının paket yolunu döndürür.
- Üretir: `clappereal_v1.py --video <yol> --metahuman <paket yolu>`. Çıkış kodu başarıda 0, `ClappeRealError` durumunda 1'dir; hata mesajı stderr'e yazılır.
- Üretir: `scripts/run-v1.ps1 -Video <yol>`. Yukarıdaki komutu UnrealEditor-Cmd ile çalıştırır.

- [ ] **Adım 1:** `build_comparison_sequence` fonksiyonunu uygula. Sahnede şunlar olur:
  - MetaHuman'ın Body izinde animasyon; ControlRig izleri silinir.
  - MetaHuman'ın yanında, kaynak videoyu Media Player ve Media Texture ile oynatan bir düzlem.
  - Sequence uzunluğu ve kare hızı animasyonla aynı olur.
- [ ] **Adım 2:** `clappereal_v1.py` ve `run-v1.ps1` dosyalarını yaz.
- [ ] **Adım 3:** Uçtan uca dene: `scripts/run-v1.ps1 -Video local/test-klip.mp4`. Beklenen: çıkış kodu 0 ve `LS_` yolu yazdırılır. Ardından editörde sahne açılır ve tasarımdaki dört kontrol (yön ve sıra, zamanlama, ayak kayması, ani yön değişimi) işaretlenir.
- [ ] **Adım 4:** Olmayan bir dosyayla çalıştır. Beklenen: Unreal açılmadan çıkış kodu 1 ve anlaşılır bir hata mesajı.
- [ ] **Adım 5:** README'ye "Çalıştırma" bölümünü ekle, `ilk-prototip.md` dosyasında "Geliştirme durumu"nu güncelle ve commit et.
