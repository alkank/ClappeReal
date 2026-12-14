# UE 5.9 API notları (V1)

14 Aralık 2026'da çalışan editörden MCP ile (`describe_toolsets`) okundu. UE 5.9.0, MetaHumanBodyTracker 1.0.0.

## Eklentiler (`.uplugin` adları)

| Ne | Eklenti adı |
|---|---|
| MetaHuman Animator | `MetaHuman` |
| Markerless gövde takibi (Fab) | `MetaHumanBodyTracker`: deneysel, `Engine/Plugins/Marketplace/MetaHumanBodyTracker_5.9` |
| Video içe aktarma | `CaptureManagerEditor` |
| MCP sunucusu ve araçları | `ModelContextProtocol`, `AllToolsets`, `AllMetaHumanToolsets` |
| Video düzlemi (karşılaştırma) | `MediaPlate` |

## V1 akışı: üç çağrı

Plandaki "Python adlarını keşfet" adımına gerek kalmadı: Epic akışın tamamını araç olarak sunuyor. Python'dan aynı işlevlere `unreal.CaptureManagerIngestBlueprintLibrary` ve `unreal.MetaHumanAnimatorScriptingSubsystem` ile ulaşılır.

1. **İçe aktarma:** `CaptureManagerIngestBlueprintLibrary.StartMonoVideoIngest(videoFilePath, audioFilePath="", slate="", takeNumber=1, conversionParams)`
   - Uzun sürer; bekleyen bir sonuç döner, sonunda `FootageCaptureData` varlığının yolunu verir.
   - **Tekrar denemeye güvenli değil:** aynı yolla iki kez çağırmak iki varlık üretir.
   - Hatalar `[IngestFailed]` veya `[Canceled]` etiketiyle başlar.
2. **Animasyon üretme:** `MetaHumanAnimatorScriptingSubsystem.GenerateAnimationFromFootage(footage, params, outputLocation)`
   - Önce `InspectFootageForPerformance(footage)` çağrılır. Dönen `Views[].Index` değeri `cameraIndex` olur, `FrameRange` değeri `processingFrameRange` olur.
   - Tek kamera için `inputType="MonoFootage"`, `enableOptions=["BodyTracking"]`, `disableOptions=["FaceTracking"]`. Identity gerekmez.
   - Sonra `Value.AnimationDataStatus` ve `Value.Diagnostics` okunur. `PartiallyProduced` kısmi sonuç demektir, `NoValidAnimationData` hatadır.
   - Başarıyı tekrar çalıştırma: oluşan Performance'ı yeniden kullan.
3. **Dışa aktarma:** `MetaHumanAnimatorScriptingSubsystem.ExportPerformanceAnimationSequence(performance, options)`
   - Gövde için `bExportFace=false`, `bExportBody=true`.
   - Hedef verilmezse animasyon **performer iskeletine** bağlanır ve yanında bir `SK_` mesh'i oluşur: ilk sonucu MetaHuman olmadan da görebiliriz.
   - MetaHuman'a aktarmak için `targetSkeletonOrSkeletalMesh` bir **Skeletal Mesh** olmalıdır (Skeleton değil). `bodyRetargeter` boş bırakılırsa standart MetaHuman retargeter'ı kullanılır.
   - Varlık zaten varsa `AssetExists` hatası verir, üzerine yazmaz. Bu yüzden her çalıştırma zaman damgalı isimle yapılır (`naming.run_names`).

## Diğer işe yarayanlar

- `GetProcessingReadiness(performance)`: işlenemiyorsa ilk eksik koşulu söyler.
- `editor_toolset.toolsets.python_scripting.PythonScriptingTools.execute_python`: editörde Python çalıştırır. Kullanmadan önce `read_me` okunmalı.
- Sequencer için: `LevelSequenceEditor.*`, `SequencerScripting.*`, `AnimationAssistantToolset.SequencerDirectorToolset`.

## İlk deneme: Seraph sahnesi (14 Aralık 2026)

The Matrix Reloaded'dan 6 saniyelik bir sahne: 1280×720, 23.976 fps, 144 kare. Kamera yavaşça yaklaşıyor, bacaklar ~2. saniyeden sonra kadrajdan çıkıyor. Klip `local/` içinde, repoda yok.

| Adım | Süre | Sonuç |
|---|---|---|
| İçe aktarma | 8 sn | fps doğru okundu (24000/1001), 0 fps sorunu çıkmadı |
| Gövde çözümü (RTX 3060 6 GB) | 348 sn | 143/144 karede gövde verisi, bellek hatası yok. Durum `PartiallyProduced` |
| Dışa aktarma | birkaç sn | `A_seraph_test`: 143 kare, 5,96 sn, `SKEL_SMPLFN` iskeleti, 64 kemik |

Hareket sahneyle tutarlı: pelvis yüksekliği ~46 cm'den ~90 cm'ye çıkıyor (oturma → kalkma) ve pelvis ~1 m ileri gidiyor (kameraya yürüme). Editörde gözle kontrol edildi.

**Standart iskelete aktarma.** `ExportPerformanceAnimationSequence` seçeneklerinde `targetSkeletonOrSkeletalMesh` olarak eklentinin `/MetaHumanBodyTracker/SKM_Body.SKM_Body` mesh'i verilince (iskeleti `metahuman_base_skel`, 342 kemik, Manny ile aynı kemik adları) varsayılan retargeter animasyonu standart iskelete aktarıyor: `A_seraph_test_MH`, 143 kare. İleri yürüme `root` kemiğine geçiyor (root Y 2 → 103 cm, Z 0), yani oyunlarda root motion olarak kullanılabilir. Hedef bir Skeleton değil Skeletal Mesh olmalı.

**Tek komutluk akış.** `clappereal.pipeline` aynı klibi baştan sona 5 dk 35 sn'de işledi (içe aktarma 7 sn, gövde çözümü 328 sn, dışa aktarma + sahne birkaç sn). Uyarı: 143/144 kare. Komut satırından (`scripts/run-v1.ps1`) editör açılışı dahil 5 dk 52 sn, çıkış kodu 0.

Not: performer iskeleti `/MetaHumanBodyTracker/SMPLFN/SKEL_SMPLFN`. Eklenti SMPL tabanlı bir gövde modeli kullanıyor.

## Bilinen tuhaflıklar

- MCP otomatik başlatma ayarının bölüm adı değişmiş: `[/Script/ModelContextProtocol.ModelContextProtocolSettings]` kullanılmalı (`...ModelContextProtocolEngine...` eskidi).
- İlk açılışta editör uzun bir "slow task" yürütür; o sırada araçlar "slow task" mesajıyla reddedilir.
- `-ExecutePythonScript` komut satırı bayrağı UE 5.9'da betik döner dönmez editörü kapatıyor (`Cmd: QUIT_EDITOR`). Tick'lerle süren uzun işler için kullanılamaz; `scripts/run-v1.ps1` bunun yerine `Saved/ClappeReal/request.json` bırakıp editörü normal açıyor, projenin `init_unreal.py`'si isteği okuyup akışı başlatıyor.
- Editör zorla kapatılırsa bir sonraki açılışta "Paketleri Geri Yükle" penceresi çıkar ve gözetimsiz akış orada bekler. `run-v1.ps1` açmadan önce `Saved/Autosaves/PackageRestoreData.json` dosyasını siliyor.
