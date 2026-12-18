# ClappeReal

*motioned to unreal*

**Her videoyu bir Unreal Engine sahnesine dönüştür.**

[English](README.md) · Türkçe

## Bir AI agent ile kurulum

Bunu Windows bilgisayarındaki bir kodlama agent'ına (Claude Code, Codex, Cursor...) yapıştır. Unreal Engine, Unity ve Blender'dan hangilerinin kurulu olduğuna bakar ve ClappeReal'i her birine kurar.

```text
Install ClappeReal (https://github.com/alkank/ClappeReal) on this Windows PC. Ask me before installing any program.

1. Check: Windows 64-bit, an NVIDIA GPU with 6 GB or more (nvidia-smi), git and uv (https://docs.astral.sh/uv/).
   Offer to install git or uv with winget if missing. If there is no NVIDIA GPU, stop and tell me why.
2. Clone the repo to a folder I choose (default %USERPROFILE%\ClappeReal), then set up stage 1 once in it:
   cd <clone>\scene
   uv sync --locked
   git clone https://github.com/facebookresearch/sam-3d-body vendor\sam-3d-body
   git -C vendor\sam-3d-body checkout -q b5c765a0d89d789985e186d396315e7590887b94
3. Find which engines are installed and tell me:
   - Unreal Engine 5.9: Engine\Binaries\Win64\UnrealEditor.exe under %USERPROFILE%\Epic Games\UE_5.9 or
     C:\Program Files\Epic Games\UE_5.9 (if not found, ask me where it is)
   - Unity 6: C:\Program Files\Unity\Hub\Editor\6000.*
   - Blender 5: C:\Program Files\Blender Foundation\Blender 5.*\blender.exe
   For a missing engine, ask me. Blender can be installed with "winget install BlenderFoundation.Blender" if I agree.
   Unreal (Epic Games Launcher) and Unity (Unity Hub) need my own account: tell me how to install them and skip them.
4. Install ClappeReal into every engine that is installed:
   - Unreal: ask which project. Download the latest release's ClappeReal-*-UE5.9-Win64.zip
     (gh release download -R alkank/ClappeReal -p "*UE5.9-Win64.zip", or the Releases page) and unzip it so that
     <project>\Plugins\ClappeReal\ClappeReal.uplugin exists. Add {"Name": "ClappeReal", "Enabled": true} to the
     .uproject "Plugins" list. Write <project>\Saved\Config\ClappeReal.json as {"folder": "<clone>", "mode": "auto"}.
     I install MetaHuman Body Tracker from Fab myself.
   - Unity: ask which Unity 6 project. Add
     "com.clappereal.unity": "https://github.com/alkank/ClappeReal.git?path=unity/com.clappereal.unity"
     to "dependencies" in Packages\manifest.json, and write ProjectSettings\ClappeReal.json as {"folder": "<clone>"}
     with forward slashes.
   - Blender: create <clone>\blender\dist, then run
     blender --command extension build --source-dir <clone>\blender\clappereal --output-dir <clone>\blender\dist
     blender --command extension install-file -r user_default -e <clone>\blender\dist\clappereal-<version>.zip
     blender --background --python-expr "import bpy; p = bpy.context.preferences.addons['bl_ext.user_default.clappereal'].preferences; p.folder = r'<clone>'; bpy.ops.wm.save_userpref()"
5. Unity and Blender use SAM 3D Body, whose checkpoint is gated. Tell me to request access at
   https://huggingface.co/facebook/sam-3d-body-vith and then run <clone>\scene\.venv\Scripts\hf.exe auth login myself.
   Never ask for or handle my Hugging Face token.
6. Finish with a summary: what you installed and where, what I still have to do, and how to start
   (Unreal and Unity: Tools > ClappeReal > Whole scene from video...; Blender: File > ClappeReal > Whole scene from video...).
```

![ClappeReal konsepti. Solda film karesi, sağda aynı sahnenin gri 3B model görünümü.](assets/ClappeReal-cover.png)

![Unreal Engine](https://img.shields.io/badge/unrealengine-%23313131.svg?style=for-the-badge&logo=unrealengine&logoColor=white)
**![Unity](https://img.shields.io/badge/unity-%23000000.svg?style=for-the-badge&logo=unity&logoColor=white)**
![Blender](https://img.shields.io/badge/blender-%23F5792A.svg?style=for-the-badge&logo=blender&logoColor=white)
![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Reliability Rating](https://sonarcloud.io/api/project_badges/measure?project=alkank_ClappeReal&metric=reliability_rating)](https://sonarcloud.io/summary/new_code?id=alkank_ClappeReal)

ClappeReal, kısa bir videodaki performansı düzenlenebilir bir Unreal Engine sahnesine taşımayı hedefliyor. İlk adım, videodaki kişinin vücut hareketlerini hazır bir karaktere otomatik aktarmak.

**Durum.** Her sekans için bir komut, toplam üç. **Sekans 1, ilk sürüm:** bir iç mekân klibi, odanın düzenlenebilir blokajına (zemin, duvarlar, pencereler, mobilya) ve film kamerasının hareketine dönüşüyor; test klibinde banklar, masa ve pencere filmle örtüşüyor, yeniden kurulan duvar gürültülü olduğu için arka duvar uyarı veriyor, o yüzden uyarılara bak. **Sekans 2, ilk sürüm:** gri manken oyuncuya göre boyutlandırılıyor ve gri bir başa oyuncunun yüz animasyonu ekleniyor; test klibinde yalnızca kollar ve omurga ölçülebildi, bu yüzden manken orada kendi oranlarında kalıyor, gerçek görüntüden boyutlandırma için hâlâ temiz, tüm vücudun göründüğü bir klip gerekiyor. **Sekans 3 çalışıyor:** 3–5 saniyelik bir klip, standart UE manken iskeletinde bir gövde animasyonuna ve bu animasyonu kaynak videonun yanında oynatan bir sahneye dönüşüyor. Üçü de ayarlanmadıkları üç film klibinde de çalıştırıldı; bkz. [film testleri](docs/film-tests.md). Yukarıdaki kapak, hedeflenen dönüşümü gösteren bir konsept çalışmasıdır.

## İlk prototip

1. Kullanıcı 3–5 saniyelik bir video verir.
2. ClappeReal videodaki kişinin vücut hareketlerini çıkarır.
3. Hareketler Unreal Engine içindeki bir karaktere otomatik aktarılır.
4. Kullanıcı animasyonu Unreal Engine'de oynatır ve kaynak videoyla karşılaştırır.

Örneğin videodaki kişi iki adım atıp arkasına bakıyorsa karakterin de aynı sırayla ve aynı zamanlamayla adım atıp dönmesi beklenir.

[Prototipin kapsamı, ilk deneme ve açık teknik kararlar](docs/first-prototype.md) (İngilizce)

## Eklenti olarak kurulum

ClappeReal bir editör eklentisidir; kendi Unreal 5.9 projenden çalıştırabilirsin.

**İndirerek** (klon ve derleyici gerekmez): [son release](https://github.com/alkank/ClappeReal/releases/latest) sayfasından `ClappeReal-1.0.0-UE5.9-Win64.zip` dosyasını indir ve projenin `Plugins/` klasörüne aç. Edit ▸ Plugins'ten **ClappeReal**'ı etkinleştir, sonra Tools ▸ ClappeReal ▸ *Set up stage 1...* komutunu bir kez çalıştır ([uv](https://docs.astral.sh/uv/) ve git gerekir). Stage 1'i `%LOCALAPPDATA%\ClappeReal\stage1-<sürüm>` klasörüne kopyalar ve Python ortamını oraya kurar. **MetaHuman Body Tracker** Fab'dan motora kurulu olmalı. Paket `scripts\build-fab-plugin.ps1` ile hazırlanır.

**Klondan** (yalnızca Python, derleyici gerekmez):

1. Bu repoyu klonla. Stage 1 (videoyu okuyan GPU modelleri) klonun `scene/` klasöründen çalışır.
2. `unreal/ClappeReal/Plugins/ClappeReal` klasörünü projenin `Plugins/` klasörüne kopyala ve Edit ▸ Plugins'ten **ClappeReal**'ı aç. Gereken motor eklentilerini kendisi açar; **MetaHuman Body Tracker** Fab'dan motora kurulu olmalı.
3. Projen bu repodaki örnek proje değilse ClappeReal klasörünü bir kez ayarla: Tools ▸ ClappeReal ▸ *Settings...* `Saved/Config/ClappeReal.json` dosyasını açar; `folder` alanına klonun yolunu yaz.
4. Tools ▸ ClappeReal ▸ *Set up stage 1...* komutunu bir kez çalıştır ([uv](https://docs.astral.sh/uv/) gerekir). Modeller (yaklaşık 6 GB) ilk çalıştırmada iner.

Sonra *Whole scene from video...*, *Room from video...*, *Character from video...* ya da *Animation from video...* seçip bir klip seç. Level hazır olunca açılır; ölçülenler ve uyarılar bir özet penceresinde görünür.

Stage 1 yaklaşık 4,7 GB ekran kartı belleği ister. Nerede çalışacağını `mode` ayarı belirler:

- **auto** (varsayılan): kartta yer varsa açık editörün yanında; yoksa editör kaydetmeni ister, kapanır, stage 1'i çalıştırır ve bitmiş level ile yeniden açılır. 6 GB'lık kartta yeniden başlatır.
- **keep_open**: her zaman editörün yanında, İptal düğmeli bir ilerleme penceresinin arkasında. 8 GB ve üzeri kartlar için.
- **restart**: stage 1 için editörü her zaman kapatır.

Stage 1'in modelleri yüklenirken yaklaşık 5 GB boş RAM (ve sayfa dosyası) da gerekir. 16 GB RAM'de önce belleği çok kullanan uygulamaları kapat ([performans](docs/performance.md)).

Aşağıdaki komutlar gözetimsiz çalıştırmalar için çalışmaya devam eder.

## Unity

Aynı bütün sahne, Unreal olmadan Unity 6'da: odanın gri kutuları, film kamerasının hareketiyle `Film_Camera` ve oyuncunun ölçülerine göre boyutlanıp onun gibi hareket eden gri bir manken. Hareket [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body)'den gelir ve Humanoid animasyon klibi olarak kaydedilir; yani herhangi bir humanoid karakter oynatabilir.

1. Bu repoyu klonlayın. Aşama 1, klonun `scene/` klasöründen çalışır.
2. Unity 6 projenizde: Window ▸ Package Manager ▸ + ▸ *Install package from git URL...* ve `https://github.com/alkank/ClappeReal.git?path=unity/com.clappereal.unity` girin.
3. Tools ▸ ClappeReal ▸ *Settings...*: klonunuzu seçin. `ProjectSettings/ClappeReal.json` dosyasına kaydedilir.
4. Tools ▸ ClappeReal ▸ *Set up stage 1...* bir kez çalıştırın ([uv](https://docs.astral.sh/uv/) ve git gerekir). Aşama 1'i ve SAM 3D Body'nin kodunu bir komut penceresinde kurar.
5. SAM 3D Body'nin modeli Hugging Face'te erişim izni ister: [facebook/sam-3d-body-vith](https://huggingface.co/facebook/sam-3d-body-vith) sayfasından erişim isteyin; izin gelince klonunuzda `scene\.venv\Scripts\hf.exe auth login` çalıştırın.

Sonra Tools ▸ ClappeReal ▸ *Whole scene from video...* seçip bir klip seçin. Aşama 1 editörün yanında, İptal düğmeli bir ilerleme çubuğunun arkasında çalışır (6 GB kartta 6 saniyelik klip için yaklaşık 5 dakika). Ardından sahne `Assets/ClappeReal/<klip>_<tarih>/` içinde bir özet ve `cover.jpg` ile açılır (film karesi ile `Film_Camera`'dan aynı kare yan yana). Play'e basın: manken ve kamera klibi izler.

Built-in render pipeline ve URP'de düz gri malzemeler gelir. HDRP henüz desteklenmiyor: sahne kurulur ama malzemeler yanlış görünebilir ve kapak görseli üretilmez.

Neler beklenmeli: hareket klibin en uzun çekimini kapsar. Oyuncunun görünmediği yerlerde manken son pozunu korur. Zeminin görünmediği yerlerde sahne kamerasının yüksekliği kayabilir; bu durumda kamera ayaklar yerde kalacak şekilde alçaltılır ve odanın yatay kenarları filmden biraz kayabilir.

Testler: `unity/ClappeRealSample` projesini açın (Unity 6000.7) ve Window ▸ General ▸ Test Runner'da EditMode testlerini çalıştırın.

## Blender

Aynı bütün sahne Blender 5'te: odanın gri kutuları bir `Room` koleksiyonunda, film kamerasının hareketiyle `Film_Camera` (etkin kamera) ve oyuncunun ölçülerine göre boyutlanmış, [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body)'den gelen hareketle anahtarlanmış gri bir manken iskeleti.

1. Bu repoyu klonlayın. Aşama 1, klonun `scene/` klasöründen çalışır.
2. Eklentiyi klondan derleyin: `blender --command extension build --source-dir blender/clappereal --output-dir blender/dist` (önce `blender/dist` klasörünü oluşturun). Blender'da: Edit ▸ Preferences ▸ Get Extensions ▸ ⌄ ▸ *Install from Disk...* ve `blender/dist/clappereal-0.1.0.zip` dosyasını seçin.
3. File ▸ ClappeReal ▸ *Settings...*: klonunuzu ve aşama 1 dosyalarının gideceği yeri seçin (varsayılan `Documents/ClappeReal`).
4. File ▸ ClappeReal ▸ *Set up stage 1...* bir kez çalıştırın ([uv](https://docs.astral.sh/uv/) ve git gerekir). Aşama 1'i ve SAM 3D Body'nin kodunu bir komut penceresinde kurar.
5. SAM 3D Body'nin modeli Hugging Face'te erişim izni ister: [facebook/sam-3d-body-vith](https://huggingface.co/facebook/sam-3d-body-vith) sayfasından erişim isteyin; izin gelince klonunuzda `scene\.venv\Scripts\hf.exe auth login` çalıştırın.

Sonra File ▸ ClappeReal ▸ *Whole scene from video...* seçip bir klip seçin. Aşama 1 Blender'ın yanında çalışır, ilerlemesi durum çubuğunda görünür (Esc iptal eder; 6 GB kartta 6 saniyelik klip için yaklaşık 5 dakika). Ardından `<klip>_<tarih>` adlı yeni bir sahne bir özet ve `cover.jpg` ile açılır (film karesi ile `Film_Camera`'dan Workbench ile çizilmiş aynı kare yan yana). Diğer sahneleriniz olduğu gibi kalır. Space'e basın: manken ve kamera klibi izler.

Neler beklenmeli: Unity'dekiyle aynı. Pozlar doğrudan hareket dosyasından gelir; bu yüzden bilekler ve omuzlar, her eklemi sınırlayan Humanoid klibin kullanıldığı Unity'dekinden biraz farklı olabilir.

Testler: klonunuzda `blender --background --factory-startup --python-exit-code 1 --python blender/tests/run.py`.

## Çalıştırma

Gerekenler: Windows, Unreal Engine 5.9 ve Fab'dan **MetaHuman Body Tracker** eklentisi (motora kurulu), 6 GB+ belleği olan bir ekran kartı.

Testler (Unreal gerekmez): `python -m unittest discover -s unreal/ClappeReal/Plugins/ClappeReal/Content/Python/tests`

### Bütün sahne: videodan oda + karakter

Tek bir Unreal level'ı elde edersiniz: Sekans 1'in odası, Sekans 2'nin ölçülü gri karakteri oyuncunun durduğu yerde ve onun gibi hareket ederek, klibin kamerasını izleyen `Film_Camera`; ayrıca `cover.jpg`: bir film karesi ve yanında Unreal'daki aynı kare.

Sahne araçlarını bir kez [scene/README.md](scene/README.md) dosyasındaki gibi kurun. Sonra Unreal Editor kapalıyken:

```powershell
.\scripts\run-scene.ps1 -Video C:\clips\shot.mp4
```

6 saniyelik bir klip yaklaşık 9 dakika sürer ([performans](docs/performance.md)): oda ve oyuncu videonun tek bir 3B kurulumundan okunur (yaklaşık 2–3 dakika), sonra editör açılır, karakteri boyutlandırıp canlandırır, level'ı kurar, kapağı çizer ve kapanır. `Content/ClappeReal/<klip>_<tarih>_combined/` içindeki `MAP_<klip>_combined` level'ını açıp **Simulate**'e basın; kapak `unreal/ClappeReal/Saved/ClappeReal/<klip>_<tarih>_combined/` içindedir.

- **En iyi girdi:** zemini görünen bir iç mekân ve tek bir oyuncu, Sekans 1 ve 2'deki gibi.
- Karakter, oyuncuyu gösteren ilk analiz karesinde ayak bileklerinin, belden yukarı çekimde kalçalarının altındaki zemine konur. Klip boyunca oyuncunun omuzlarının baktığı yöne bakar. Oyuncu bulunamazsa kameranın 3 m önünde, kameraya dönük durur ve bir uyarı bunu söyler.
- Oda, Sekans 1'deki gibi yalnızca kutulardan oluşur: oturan bir oyuncunun bacakları oturduğu bankın kutusuna gömülebilir.

### Sekans 1: videodan sahne blokajı

Sonuç, metre ölçeğinde zemin, duvarlar, pencere ve kapılar ile mobilya için dokusuz, adlandırılmış kutuların olduğu bir Unreal level'ı ve klipteki kamerayı takip eden bir `Film_Camera`. `Film_Camera`'dan bakınca kutular videodaki mobilyanın üstüne oturur; böylece film referansından bir oyun bölümünün ya da çekimin blokajını çıkarabilirsin.

Önce sahne araçlarını bir kez [scene/README.md](scene/README.md)'deki gibi kur (İngilizce). Sonra Unreal Editor kapalıyken:

```powershell
.\scripts\run-sequence1.ps1 -Video C:\klipler\oda.mp4
```

6 saniyelik bir klip için ~2 dakika sürer ([performans](docs/performance.md)): önce oda videodan okunur, sonra editör açılır, level'ı kurar ve kapanır. `Content/ClappeReal/<klip>_<tarih>_scene/` içindeki `MAP_<klip>_scene` level'ını aç, `LS_<klip>_scene` sequence'ını oynat.

- **En iyi girdi:** zeminin göründüğü, kameranın çoğunlukla sabit olduğu bir iç mekân. Zemin görünmüyorsa çalışma "No floor found" mesajıyla durur, editör açılmaz.
- Kameranın arkasına ya da yanına hiçbir şey konmaz, hiçbir nesne uydurulmaz: yalnızca videoda görünen.
- Kameranın yalnızca bir kısmını gördüğü kutu tamamlanır (zemine kadar, en az bir derinlik) ve adı `_estimated` ile biter.
- Kutusu videoyla örtüşmeyen parçalar sonda uyarı olarak listelenir.

Editör ve komut satırı mesajları İngilizcedir.

### Sekans 2: videodan ölçülü karakter

Sonuç, Sekans 3'ün gövde animasyonu: kemikleri oyuncunun ölçülen uyluk, baldır, kol, omurga ve omuz uzunluğuna göre uzatılmış gri bir manken ve üstünde oyuncunun yüz animasyonunu taşıyan gri bir baş. Aynı animasyon düz mankene de aktarılır; hangisini istersen retarget edebilirsin.

Önce sahne araçlarını bir kez [scene/README.md](scene/README.md)'deki gibi kur (İngilizce). Sonra Unreal Editor kapalıyken:

```powershell
.\scripts\run-sequence2.ps1 -Video C:\klipler\cekim.mp4
```

6 saniyelik bir klip için ~10 dakika sürer ([performans](docs/performance.md)): önce oyuncu videodan ölçülür (~3 dakika), sonra editör açılır, mankeni boyutlandırır, gövdeyi ve yüzü çözer, level'ı kurar ve kapanır. `Content/ClappeReal/<klip>_<tarih>_character/` içindeki `MAP_<klip>_character` level'ını aç, **Simulate**'e bas (baş gövdeyi yalnızca dünya çalışırken takip eder); sequence oynar.

- **En iyi girdi:** tek kişi, tüm vücut kadrajda, yüzü kameraya dönük. Kimse yoksa çalışma "No person found" mesajıyla durur, editör açılmaz.
- Uzunluklar tahmindir: her biri yalnızca yeterince karede görüldüyse, kareden kareye tutarlıysa, vücudun öbür tarafıyla uyuştuysa ve mankeninkinin 0.7–1.4 katı arasındaysa kullanılır. Gerisi mankenin uzunluğunda kalır; çalışmanın sonunda hangileri olduğu yazılır. Boyun ve kalça genişliği ölçülür ama henüz uygulanmaz.
- Karelerin yarısından azında yüz görünüyorsa baş sabit kalır ve bir uyarı bunu söyler.
- Klipte birden fazla kişi varsa en büyüğü ölçülür ve bir uyarı bunu söyler; oyuncunun ana figür olduğu bir çekim kullan.

### Sekans 3: videodan gövde animasyonu

Unreal Editor kapalıyken PowerShell'de:

```powershell
.\scripts\run-sequence3.ps1 -Video C:\klipler\sahne.mp4
```

Editör açılır, videoyu işler (6 GB'lık bir dizüstü ekran kartında 6 saniyelik klip için ~6 dakika; bkz. [performans](docs/performance.md)) ve kapanır. Sonra `unreal/ClappeReal/ClappeReal.uproject` projesini açıp `Content/ClappeReal/<klip>_<tarih>/` klasöründeki `MAP_<klip>` level'ını aç, `LS_<klip>` sequence'ını oynat. Karakter sade bir UE mankenidir (`SKM_UEFN_Body`). Animasyon (`A_<klip>`) onun standart iskeletindedir, kendi karakterine retarget edebilirsin. Başka bir Skeletal Mesh'e aktarmak için `-Target` ver; örneğin MetaHuman gövde iskeleti için `-Target /MetaHumanBodyTracker/SKM_Body` (kafasız gövde).

Editör zaten açıksa Output Log'daki Python satırına yaz:

```
py clappereal_sequence3.py --video "C:/klipler/sahne.mp4"
```

**En iyi girdi:** kişinin tüm vücudu kadrajda olmalı. Kadraj dışına çıkan uzuvlar takip edilmez: kişi yürürken bacaklar kesikse karakterin bacakları sabit kalır, sadece ileri kayar.

## Uzun vadeli hedef

Videodaki kişinin görünümünü, hareketlerini ve çevresini aynı 3B sahnede yeniden oluşturmak istiyoruz. Kullanıcı, kaydedilen performansı koruyarak karakteri değiştirebilmeli, kamerayı başka bir açıya taşıyabilmeli ve sahnenin ışığını ayarlayabilmeli.

## Ekran görüntüleri

Test klibindeki (*The Matrix Reloaded*, Seraph'ın testi) ve bir film klibindeki sonuçlar; film kareleri yalnızca karşılaştırma için gösterilir.

**Bütün sahne.** `run-scene.ps1`'in kapağı: film karesi 3 ve yanında Unreal'da `Film_Camera`'dan aynı kare; odanın kutuları ve Seraph'ın oturduğu yerde gri karakter:

![Bütün sahne: bir film karesi ve yanında odanın kutuları ile gri karakterin olduğu Unreal level'ı](assets/screenshots/combined-scene-cover.jpg)

**Sekans 1 · sahne blokajı.** Zemin, arka duvar, pencere, iki bank ve masa, filmin üstüne çizilmiş kutular olarak:

![Sekans 1: klibin dört karesine çizilmiş blokaj kutuları](assets/screenshots/sequence1-blockout-on-film.jpg)

Aynı kutular Unreal'da, `Film_Camera`'dan bakılıp filmin üstüne bindirilmiş:

![Sekans 1: Film_Camera'dan Unreal level'ı, filmin üstünde, kare 4 ve 80](assets/screenshots/sequence1-unreal-vs-film.jpg)

**Sekans 2 · ölçülü karakter.** Klipten ölçülenler (yeşil: kullanıldı; kırmızı: mankenin uzunluğu korundu):

![Sekans 2: klibin bir karesinde ölçülen eklemler ve segment uzunlukları](assets/screenshots/sequence2-measurement.jpg)

Kemik boyutlandırma: sade manken (solda) ve uyluğu ile üst kolu uzatılmış olan (sağda), deri kemiklerle birlikte gerilmiş:

![Sekans 2: sade manken ve boyutlandırılmış manken yan yana](assets/screenshots/sequence2-sized-mannequin.jpg)

Unreal'daki karakter, yanında oynayan kaynak videodaki oyuncu gibi oturuyor:

![Sekans 2: Unreal'daki gri karakter, oynayan kaynak videonun yanında](assets/screenshots/sequence2-character-in-unreal.jpg)

**Sekans 3 · gövde animasyonu.** Bir film klibinde (*Parasite*, bkz. [film testleri](docs/film-tests.md)): sade mankenin oyuncu gibi hareket etmesi, aynı film karelerinin yanında:

![Sekans 3: film kareleri 10 ve 82, Unreal'daki animasyonlu mankenin yanında](assets/screenshots/sequence3-body-animation.jpg)

## Görseller

- [ClappeReal logosu](assets/ClappeReal-logo.png) · Dairesel klaket simgesi ve marka adı
- [Güncel kapak](assets/ClappeReal-cover.png) · Film karesinden 3B sahneye geçiş, 780 × 438 piksel
