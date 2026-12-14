# İlk prototip · Videodan MetaHuman’a hareket aktarımı

**Hedef** — Kullanıcı 3–5 saniyelik bir video yüklediğinde, videodaki karakterin vücut hareketlerini Unreal Engine’de hazır bir MetaHuman üzerinde izleyebilsin. Kullanıcının her pozu elle oluşturması veya kemikleri tek tek eşleştirmesi gerekmesin.

## İlk deneme önerisi

İlk test için sabit kamerayla çekilmiş, kesintisiz ve tek kişinin baştan ayağa göründüğü bir klip seçelim. Bu koşullar, hareket aktarımındaki hataları ayırt etmeyi kolaylaştırır. Desteklenecek tüm video türleri henüz belirlenmedi.

Dört saniyelik örnek çekimde kişi kısa süre hareketsiz durur, sağ kolunu kaldırır, yana bir adım atar ve kolunu indirir. Bu hareketler yönü, zamanlamayı ve ayak temasını tek klipte kontrol etmeyi sağlar.

| Kontrol | Beklenen sonuç |
| --- | --- |
| Otomatik aktarım | Video seçildikten sonra MetaHuman üzerinde oynatılabilir bir animasyon oluşur. |
| Yön ve sıra | MetaHuman sağ kolunu kaldırır, aynı yöne adım atar ve kolunu indirir. |
| Zamanlama | Kolun kalktığı, ayağın yere bastığı ve kolun indiği anlar kaynak videoyla örtüşür. |
| Hareket kalitesi | Sabit duran ayak belirgin biçimde kaymaz. Kol ve bacaklarda ani yön değişimleri görülmez. |

## Sonraki aşamalar

Karakterin yüzünü ve kıyafetlerini videodan oluşturma, mimikleri aktarma, mekânı modelleme ve kamera ile ışığı eşleştirme daha sonraki aşamalarda ele alınacak.

## Açık teknik kararlar

- Hangi Unreal Engine sürümü ve hareket yakalama aracı kullanılacak?
- Video seçimi Unreal Editor içinden mi, ayrı bir uygulamadan mı yapılacak?
- Animasyon projeye hangi biçimde kaydedilecek ve nasıl oynatılacak?

İlk iki soru yanıtlandı: Unreal Engine 5.9 ve Epic'in Markerless Motion Capture eklentisi kullanılacak, video Unreal Editor içinden seçilecek. Ayrıntılar [V1 tasarımında](superpowers/specs/2026-12-14-v1-videodan-metahumana-design.md).

## Geliştirme durumu

V1 çalışıyor (14 Aralık 2026). Tek komut bir videoyu içe aktarıyor, gövde hareketini çıkarıyor, standart MetaHuman gövde iskeletine (`metahuman_base_skel`, Manny ile uyumlu kemik adları) aktarıyor ve karşılaştırma sahnesi kuruyor: dokusuz bir gövde animasyonu oynatırken yanında kaynak video dönüyor. İlk deneme The Matrix Reloaded'dan 6 saniyelik bir sahneyle yapıldı; sonuçlar [API notlarında](api-notlari.md).

Şimdilik yalnızca gövde aktarılıyor; yüz, parmaklar ve mekân sonraki aşamalarda.

[ClappeReal ana sayfasına dön](../README.md)
