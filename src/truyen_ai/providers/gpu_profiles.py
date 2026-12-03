"""Image workflows and their minimum Vast worker requirements."""
import json
from dataclasses import dataclass
from pathlib import Path


WORKFLOWS = Path(__file__).with_name("workflows")


@dataclass(frozen=True)
class ImageProfile:
    id: str
    label: str
    disk_gb: int
    vram_mib: int
    ram_mib: int
    download_gb: float
    max_batch: int
    gpus: tuple[str, ...]
    manifest: dict


def profile(key, label, disk, vram, ram, download, batch, gpus):
    manifest = json.loads((WORKFLOWS / f"{key}.json").read_text(encoding="utf-8"))
    return ImageProfile(key, label, disk, vram, ram, download, batch, gpus, manifest)


QWEN = profile("qwen-image-edit-2511", "Qwen-Image-Edit-2511 BF16", 100, 47000, 60000, 57.70, 1, (
    "RTX A6000", "RTX 6000Ada", "L40", "L40S", "RTX PRO 5000", "RTX PRO 6000 S", "RTX PRO 6000 WS",
    "RTX PRO 6000 Max-Q", "RTX 6000D", "A100 PCIE", "A100 SXM4", "H100 PCIE", "H100 SXM", "H200",
))
KLEIN = profile("flux2-klein", "FLUX.2 Klein 4B FP8", 65, 23000, 32000, 11, 8, (
    "RTX 3090", "RTX 3090 Ti", "RTX 4090", "RTX 5090", *QWEN.gpus,
))
PROFILES = {item.id: item for item in (QWEN, KLEIN)}
