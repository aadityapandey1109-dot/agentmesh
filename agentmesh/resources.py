"""Local measurements and scheduler admission checks."""
import os
from pathlib import Path
import shutil


def configured_limit(key, default, *, minimum=0, maximum=2_147_483_647):
    raw = os.environ.get(key)
    try:
        value = int(raw) if raw is not None else default
    except ValueError:
        return default
    return value if minimum <= value <= maximum else default


def sample_resources(root):
    anchor = Path(root).resolve()
    while not anchor.exists() and anchor.parent != anchor:
        anchor = anchor.parent
    disk = shutil.disk_usage(anchor)
    try:
        load = os.getloadavg()[0]
    except (AttributeError, OSError):
        load = None
    try:
        import psutil
    except ImportError:
        available_memory = total_memory = None
    else:
        memory = psutil.virtual_memory()
        available_memory, total_memory = memory.available, memory.total
    min_disk = configured_limit("AGENTMESH_MIN_FREE_DISK_MB", 256) * 1024 * 1024
    min_memory = configured_limit("AGENTMESH_MIN_FREE_MEMORY_MB", 0) * 1024 * 1024
    warnings = []
    if disk.free < min_disk:
        warnings.append("Worktree storage is below the configured free disk limit.")
    if min_memory and available_memory is None:
        warnings.append("The configured memory limit requires the optional monitoring dependencies.")
    elif available_memory is not None and available_memory < min_memory:
        warnings.append("Available memory is below the configured free memory limit.")
    return {
        "cpu_logical": os.cpu_count(), "load_average_1m": load, "disk_free": disk.free,
        "disk_total": disk.total, "memory_available": available_memory, "memory_total": total_memory,
        "warnings": warnings,
    }
