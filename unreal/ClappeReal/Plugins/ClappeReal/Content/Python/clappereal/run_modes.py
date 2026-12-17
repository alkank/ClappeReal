"""Choose how a plugin run uses the GPU: keep the editor open, or close it while stage 1 runs. No unreal import."""

# Stage 1 (the whole scene on seraph_test.mp4) alone on an RTX 3060 Laptop 6 GB: 1203 -> 5903 MiB used, 2026-12-17.
# Beside the open editor only 3822 MiB was free and 2 of 3 runs crashed loading the weights (docs/performance.md).
STAGE1_PEAK_MIB = 4700
MARGIN_MIB = 512


def free_memory_mib(nvidia_smi_csv: str):
    """Free MiB of the first GPU from `nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader,nounits`,
    or None when the text can't be read."""
    lines = (nvidia_smi_csv or "").strip().splitlines()
    if not lines:
        return None
    parts = [p.strip() for p in lines[0].split(",")]
    if len(parts) != 2:
        return None
    try:
        return int(float(parts[1]))
    except ValueError:
        return None


def choose_mode(setting: str, free_mib, peak_mib: int = STAGE1_PEAK_MIB, margin_mib: int = MARGIN_MIB):
    """("keep_open" | "restart", reason). The setting wins unless it is "auto"."""
    if setting in ("keep_open", "restart"):
        return setting, f"the Stage 1 mode setting is {setting}"
    need = peak_mib + margin_mib
    if free_mib is None:
        return "restart", "the GPU's free memory could not be read"
    if free_mib >= need:
        return "keep_open", f"{free_mib} MiB of GPU memory is free; stage 1 needs about {need} MiB"
    return "restart", f"only {free_mib} MiB of GPU memory is free; stage 1 needs about {need} MiB"
