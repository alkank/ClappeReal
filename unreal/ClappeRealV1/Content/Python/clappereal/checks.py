"""Unreal'a bağımlı olmayan sonuç denetimleri: her adımın çıktısını okuyup anlaşılır hata ya da uyarıya çevirir."""

GPU_HINTS = ("out of memory", "outofmemory", "vram", "device removed", "device lost", "allocation failed")


class ClappeRealError(Exception):
    """Kullanıcıya gösterilecek, akışı durduran hata."""


def check_ingest(error: str, capture_data_path: str) -> str:
    if error.startswith("[Canceled]"):
        raise ClappeRealError("Video içe aktarma iptal edildi.")
    if error:
        raise ClappeRealError(f"Video içe aktarılamadı: {error}")
    if not capture_data_path:
        raise ClappeRealError("Video içe aktarıldı ama Capture Data varlığı oluşmadı.")
    return capture_data_path


def pick_view(view_indices: list, body_available: bool, frame_count: int) -> int:
    if not view_indices:
        raise ClappeRealError("Videoda kullanılabilir kamera görüntüsü bulunamadı.")
    if not body_available:
        raise ClappeRealError("Bu video için gövde takibi kullanılamıyor (MetaHumanBodyTracker eklentisi açık mı?).")
    if frame_count <= 0:
        raise ClappeRealError("Videoda işlenecek kare yok.")
    return view_indices[0]


def check_generation(error: str, status: str, body_frames: int, total_frames: int) -> list:
    if error:
        if any(h in error.lower() for h in GPU_HINTS):
            raise ClappeRealError(
                "Gövde çözümü ekran kartı belleği yetmediği için durdu. Daha kısa ya da 720p bir klip dene, "
                f"diğer GPU kullanan programları kapat. Ayrıntı: {error}"
            )
        raise ClappeRealError(f"Gövde çözümü başarısız: {error}")
    if status == "NoValidAnimationData" or body_frames <= 0:
        raise ClappeRealError(
            "Videodan animasyon çıkarılamadı: hiçbir karede gövde bulunamadı. Kişi kadrajda ve görünür mü?"
        )
    warnings = []
    if body_frames < total_frames:
        warnings.append(f"Gövde {body_frames}/{total_frames} karede çözüldü; eksik kareler animasyonda boşluk olabilir.")
    return warnings


def check_export(error_code: str, error_message: str, frame_count: int) -> None:
    if error_code and error_code.lower() != "none":
        raise ClappeRealError(f"Animasyon dışa aktarılamadı ({error_code}): {error_message}")
    if frame_count <= 0:
        raise ClappeRealError("Dışa aktarılan animasyon boş (0 kare).")
