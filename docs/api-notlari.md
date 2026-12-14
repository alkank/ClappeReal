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

Hareket sahneyle tutarlı: pelvis yüksekliği ~46 cm'den ~90 cm'ye çıkıyor (oturma → kalkma) ve pelvis ~1 m ileri gidiyor (kameraya yürüme). Gözle kontrol ve MetaHuman'a aktarma henüz yapılmadı.

Not: performer iskeleti `/MetaHumanBodyTracker/SMPLFN/SKEL_SMPLFN`. Eklenti SMPL tabanlı bir gövde modeli kullanıyor.

## Bilinen tuhaflıklar

- MCP otomatik başlatma ayarının bölüm adı değişmiş: `[/Script/ModelContextProtocol.ModelContextProtocolSettings]` kullanılmalı (`...ModelContextProtocolEngine...` eskidi).
- İlk açılışta editör uzun bir "slow task" yürütür; o sırada araçlar "slow task" mesajıyla reddedilir.
