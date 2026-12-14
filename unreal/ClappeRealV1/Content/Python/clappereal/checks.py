"""Result checks with no Unreal dependency: turn each step's output into a clear error or warning."""

GPU_HINTS = ("out of memory", "outofmemory", "vram", "device removed", "device lost", "allocation failed")


class ClappeRealError(Exception):
    """An error shown to the user that stops the pipeline."""


def check_ingest(error: str, capture_data_path: str) -> str:
    if error.startswith("[Canceled]"):
        raise ClappeRealError("Video ingest was canceled.")
    if error:
        raise ClappeRealError(f"Video ingest failed: {error}")
    if not capture_data_path:
        raise ClappeRealError("Video was ingested but no Capture Data asset was created.")
    return capture_data_path


def pick_view(view_indices: list, body_available: bool, frame_count: int) -> int:
    if not view_indices:
        raise ClappeRealError("No usable camera view found in the video.")
    if not body_available:
        raise ClappeRealError("Body tracking is not available for this video (is the MetaHumanBodyTracker plugin enabled?).")
    if frame_count <= 0:
        raise ClappeRealError("The video has no frames to process.")
    return view_indices[0]


def check_generation(error: str, status: str, body_frames: int, total_frames: int) -> list:
    if error:
        if any(h in error.lower() for h in GPU_HINTS):
            raise ClappeRealError(
                "Body solve stopped because the GPU ran out of memory. Try a shorter or 720p clip "
                f"and close other programs using the GPU. Details: {error}"
            )
        raise ClappeRealError(f"Body solve failed: {error}")
    if status == "NoValidAnimationData" or body_frames <= 0:
        raise ClappeRealError(
            "No animation could be extracted: no body was found in any frame. Is the person in frame and visible?"
        )
    warnings = []
    if body_frames < total_frames:
        warnings.append(f"Body solved in {body_frames}/{total_frames} frames; missing frames may leave gaps in the animation.")
    return warnings


def check_export(error_code: str, error_message: str, frame_count: int) -> None:
    if error_code and error_code.lower() != "none":
        raise ClappeRealError(f"Animation export failed ({error_code}): {error_message}")
    if frame_count <= 0:
        raise ClappeRealError("The exported animation is empty (0 frames).")
