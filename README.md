# ClappeReal

*motioned to unreal*

**Turn any video into an Unreal Engine scene.**

![ClappeReal konsepti. Solda film karesi, sağda aynı sahnenin gri 3B model görünümü.](assets/ClappeReal-cover.png)

ClappeReal, kısa bir videodaki performansı düzenlenebilir bir Unreal Engine sahnesine taşımayı hedefliyor. İlk adım, videodaki kişinin vücut hareketlerini hazır bir MetaHuman karakterine otomatik aktarmak.

**Durum · Tasarım aşamasında.** İlk prototipin kapsamı belirlendi. Depoda henüz çalıştırılabilir kod veya Unreal Engine projesi yok. Yukarıdaki kapak, hedeflenen dönüşümü gösteren bir konsept çalışmasıdır.

## İlk prototip

1. Kullanıcı 3–5 saniyelik bir video yükler.
2. ClappeReal videodaki karakterin vücut hareketlerini çıkarır.
3. Sistem hareketleri Unreal Engine içindeki bir MetaHuman’a otomatik aktarır.
4. Kullanıcı animasyonu Unreal Engine’de oynatır ve kaynak videoyla karşılaştırır.

Örneğin videodaki kişi iki adım atıp arkasına bakıyorsa MetaHuman’ın da aynı sırayla ve aynı zamanlamayla adım atıp dönmesi beklenir.

[Prototipin kapsamı, ilk deneme ve açık teknik kararlar](docs/ilk-prototip.md)

## Çalıştırma

Gerekenler: Windows, Unreal Engine 5.9 ve Fab'dan **MetaHuman Body Tracker** eklentisi (motora kurulu), 6 GB+ ekran kartı.

Unreal Editor kapalıyken PowerShell'de:

```powershell
.\scripts\run-v1.ps1 -Video C:\klipler\sahne.mp4
```

Editör açılır, videoyu işler (6 saniyelik klip için ~6 dakika) ve kapanır. Sonra `unreal/ClappeRealV1/ClappeRealV1.uproject` projesini açıp `Content/ClappeReal/<klip>_<tarih>/` klasöründeki `MAP_<klip>` level'ını aç, `LS_<klip>` sequence'ını oynat. Karakter dokusuz bir gövdedir; animasyon (`A_<klip>`) standart MetaHuman gövde iskeletindedir, kendi karakterine retarget edebilirsin.

Editör zaten açıksa Output Log'daki Python satırına yaz:

```
py clappereal_v1.py --video "C:/klipler/sahne.mp4"
```

Testler (Unreal gerekmez): `python -m unittest discover -s unreal/ClappeRealV1/Content/Python/tests`

## Uzun vadeli hedef

Videodaki karakterin görünümünü, hareketlerini ve çevresini aynı 3B sahnede yeniden oluşturmak istiyoruz. Kullanıcı, kaydedilen performansı koruyarak karakteri değiştirebilmeli, kamerayı başka bir açıya taşıyabilmeli ve sahnenin ışığını ayarlayabilmeli.

## Görseller

- [ClappeReal logosu](assets/ClappeReal-logo.png) · Dairesel klaket simgesi ve marka adı
- [Güncel kapak](assets/ClappeReal-cover.png) · Film karesinden 3B sahneye geçiş, 780 × 438 piksel
