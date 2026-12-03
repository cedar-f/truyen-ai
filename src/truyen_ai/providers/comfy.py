"""ComfyUI requests over the rental's private transport."""
from __future__ import annotations

import hashlib
import io
import json
import secrets
import time
import uuid
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from PIL import Image, ImageOps

from ..image_masks import repair_crop, stitch_crop
from ..lora_library import Adapter
from .gpu_profiles import KLEIN, QWEN, QWEN_FP8
from .vast import VastError

FLUX = KLEIN.manifest
RETRYABLE_BATCH = ("out of memory", "allocation on device", "cuda error: out of memory", "studio_batch_shape")
MB = 1024 * 1024


@dataclass
class Frame:
    tag: str
    prompt: str
    references: list[Path]
    width: int
    height: int
    edit: bool = False
    region: tuple[int, int, int, int] | None = None
    loras: tuple[Adapter, ...] = ()

    @property
    def group(self):
        return (self.width, self.height, len(self.references))


class BatchTuner:
    """Try the next size after a warm batch, keep it only if throughput improves."""
    def __init__(self, maximum):
        self.maximum = maximum
        self.size = 1
        self.warm = False
        self.best_size = 1
        self.best_rate = 0.0

    def capacity(self, frames, free_mib):
        reserve = 1400 + 400 * frames[0].group[2]
        headroom = free_mib is not None and free_mib >= reserve + 650 * (self.size + 1)
        count = self.size + 1 if self.best_rate and headroom else self.size
        return min(len(frames), self.maximum, count)

    def success(self, count, elapsed, ceiling):
        if not self.warm:
            self.warm = True
            return
        rate = count / max(elapsed, 0.001)
        if count < self.size:
            return
        if count == self.size or rate >= self.best_rate * 1.06:
            self.size = self.best_size = count
            self.best_rate = rate
        elif count > self.size:
            self.maximum = min(self.maximum, count - 1)
        self.maximum = min(self.maximum, ceiling)

    def failure(self, count):
        self.maximum = min(self.maximum, max(1, count // 2))
        self.size = min(self.best_size, self.maximum)


def frame_dimensions(size):
    return tuple(max(16, round(dimension / 16) * 16) for dimension in size)


def graph_for(frames, uploads, seed, prefix):
    graph = {}

    def node(name, **inputs):
        key = str(len(graph) + 1)
        graph[key] = {"class_type": name, "inputs": inputs}
        return [key, 0]

    model = node("UNETLoader", unet_name=FLUX["unet_name"], weight_dtype="default")
    clip = node("CLIPLoader", clip_name=FLUX["clip_name"], type="flux2")
    vae = node("VAELoader", vae_name=FLUX["vae_name"])
    latents = {}
    conditioning = []
    for frame, names in zip(frames, uploads, strict=True):
        condition = node("CLIPTextEncode", clip=clip, text=frame.prompt)
        for name in names:
            if name not in latents:
                pixels = node("LoadImage", image=name)
                latents[name] = node("VAEEncode", pixels=pixels, vae=vae)
            condition = node("ReferenceLatent", conditioning=condition, latent=latents[name])
        conditioning.append(condition)
    first, *rest = conditioning
    if rest:
        first = node("StudioFluxBatchConditioning", first=first,
                     **{f"item_{index}": ref for index, ref in enumerate(rest, 2)})
    width, height = frames[0].width, frames[0].height
    noise = node("RandomNoise", noise_seed=seed)
    guider = node("BasicGuider", model=model, conditioning=first)
    sampler = node("KSamplerSelect", sampler_name="euler")
    sigmas = node("Flux2Scheduler", steps=FLUX["steps"], width=width, height=height)
    empty = node("EmptyFlux2LatentImage", width=width, height=height, batch_size=len(frames))
    samples = node("SamplerCustomAdvanced", noise=noise, guider=guider, sampler=sampler, sigmas=sigmas,
                   latent_image=empty)
    image = node("VAEDecode", samples=samples, vae=vae)
    node("SaveImage", images=image, filename_prefix=prefix)
    return graph


def qwen_graph(frame, uploads, seed, prefix, profile=QWEN):
    graph = {}

    def node(name, **inputs):
        key = str(len(graph) + 1)
        graph[key] = {"class_type": name, "inputs": inputs}
        return [key, 0]

    config = profile.manifest
    unet = node("UNETLoader", unet_name=config["unet_name"], weight_dtype="default")
    for lora in frame.loras:
        unet = node("LoraLoaderModelOnly", model=unet, lora_name=lora.filename, strength_model=lora.strength)
    flow = node("ModelSamplingAuraFlow", model=unet, shift=3.1)
    model = node("CFGNorm", model=flow, strength=1.0)
    clip = node("CLIPLoader", clip_name=config["clip_name"], type="qwen_image", device="default")
    vae = node("VAELoader", vae_name=config["vae_name"])
    editing = bool(frame.edit and uploads and not frame.region)
    references = {}
    for index, name in enumerate(uploads, 1):
        image = node("LoadImage", image=name)
        if editing and index == 1:
            image = node("ImageScale", image=image, upscale_method="lanczos", width=frame.width,
                         height=frame.height, crop="center")
        references[f"image{index}"] = image

    def condition(prompt):
        encoded = node("TextEncodeQwenImageEditPlus", clip=clip, vae=vae, prompt=prompt, **references)
        return node("FluxKontextMultiReferenceLatentMethod", conditioning=encoded,
                    reference_latents_method="index_timestep_zero")

    positive = condition(frame.prompt)
    negative = condition(config["negative_prompt"])
    if editing:
        latent = node("VAEEncode", pixels=references["image1"], vae=vae)
    else:
        latent = node("EmptySD3LatentImage", width=frame.width, height=frame.height, batch_size=1)
    samples = node("KSampler", model=model, positive=positive, negative=negative, latent_image=latent, seed=seed,
                   steps=config["region_steps"] if frame.region else config["steps"], cfg=config.get("cfg", 4.0),
                   sampler_name="euler", scheduler="simple",
                   denoise=.70 if editing else 1.0)
    image = node("VAEDecode", samples=samples, vae=vae)
    node("SaveImage", images=image, filename_prefix=prefix)
    return graph


class Comfy:
    def __init__(self, origin, rental, profile=KLEIN):
        self.origin, self.rental = origin, rental
        self.profile = profile
        self.http = build_opener(ProxyHandler({}))
        self.uploads = {}

    def request(self, path, *, method="GET", body=None, content_type="application/json", binary=False, timeout=8):
        self.rental.checkpoint()
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        request = Request(self.origin + path, data=body, method=method, headers={"Content-Type": content_type})
        try:
            with self.http.open(request, timeout=timeout) as response:
                return response.read() if binary else json.load(response)
        except HTTPError as exc:
            detail = exc.read(800).decode(errors="replace")
            exc.close()
            raise VastError(f"ComfyUI {path.split('?')[0]} trả HTTP {exc.code}. {detail}") from None
        except (URLError, OSError, ValueError) as exc:
            raise VastError("Chưa kết nối được với ComfyUI qua SSH.") from exc

    def upload(self, path, reference_size, *, square=True):
        with Image.open(path) as image:
            image = ImageOps.contain(ImageOps.exif_transpose(image).convert("RGB"), (reference_size, reference_size))
            if square:
                canvas = Image.new("RGB", (reference_size, reference_size), "#808080")
                canvas.paste(image, ((reference_size - image.width) // 2, (reference_size - image.height) // 2))
                image = canvas
            return self.upload_pixels(image)

    def upload_pixels(self, image):
        payload = io.BytesIO()
        image.save(payload, format="PNG")
        data = payload.getvalue()
        fingerprint = hashlib.sha256(data).hexdigest()[:28]
        if fingerprint not in self.uploads:
            boundary = uuid.uuid4().hex
            filename = f"studio-{fingerprint}.png"
            body = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{filename}"\r\n'
                'Content-Type: image/png\r\n\r\n'
            ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
            result = self.request("/upload/image", method="POST", body=body,
                                  content_type=f"multipart/form-data; boundary={boundary}", timeout=20)
            self.uploads[fingerprint] = "/".join(filter(None, (result.get("subfolder"), result["name"])))
        return self.uploads[fingerprint]

    def usage(self):
        try:
            device = next(iter(self.request("/system_stats").get("devices", [])), {})
        except VastError:
            return {}
        stats = {key: round(device[val] / MB) for key, val in (
            ("vramFreeMiB", "vram_free"), ("vramTotalMiB", "vram_total"),
        ) if isinstance(device.get(val), (int, float))}
        if "vramFreeMiB" in stats and "vramTotalMiB" in stats:
            stats["vramUsedMiB"] = stats["vramTotalMiB"] - stats["vramFreeMiB"]
        return stats

    def render(self, frames):
        seed = secrets.randbits(52)
        prefix = "studio/" + uuid.uuid4().hex[:16]
        uploading = time.monotonic()
        crop = None
        if self.profile in (QWEN, QWEN_FP8):
            frame, = frames
            paths = frame.references
            uploads = []
            if frame.region:
                crop = repair_crop(paths[0], frame.region)
                pixels = crop[1].convert("RGB")
                scale = 1024 / max(pixels.size)
                width, height = frame_dimensions([size * scale for size in pixels.size])
                frame = replace(frame, width=width, height=height)
                uploads.append(self.upload_pixels(pixels.resize((width, height), Image.Resampling.LANCZOS)))
                paths = paths[1:]
            uploads.extend(self.upload(path, 1792, square=False) for path in paths)
            graph = qwen_graph(frame, uploads, seed, prefix, self.profile)
        else:
            reference_size = 384 if len(frames[0].references) > 6 else 512
            uploads = [[self.upload(path, reference_size) for path in frame.references] for frame in frames]
            graph = graph_for(frames, uploads, seed, prefix)
        began = time.monotonic()
        result = self.request("/prompt", method="POST", body={"prompt": graph})
        prompt_id = result["prompt_id"]
        while True:
            self.rental.pause(0.7)
            row = self.request(f"/history/{prompt_id}").get(prompt_id)
            if row:
                break
        status = row.get("status", {})
        if status.get("status_str") != "success":
            details = [str(event.get("exception_message", ""))
                       for name, event in status.get("messages", []) if name == "execution_error"]
            raise VastError("ComfyUI không tạo được ảnh. " + " ".join(details)[:300])
        duration = time.monotonic() - began
        timeline = {event: data.get("timestamp") for event, data in status.get("messages", [])
                    if event in {"execution_start", "execution_success"}}
        compute = None
        if all(isinstance(timeline.get(key), (int, float)) for key in ("execution_start", "execution_success")):
            compute = round((timeline["execution_success"] - timeline["execution_start"]) / 1000, 2)
        outputs = [image for value in row.get("outputs", {}).values() for image in value.get("images", [])]
        if len(outputs) != len(frames):
            raise VastError(f"ComfyUI trả {len(outputs)} ảnh cho batch {len(frames)} khung.")
        receiving = time.monotonic()
        images = []
        for output in outputs:
            query = urlencode({key: output[key] for key in ("filename", "subfolder", "type")})
            data = self.request("/view?" + query, binary=True, timeout=20)
            images.append(stitch_crop(crop, data) if crop else data)
        return images, {
            "promptId": prompt_id, "seed": seed, "seconds": round(duration, 2), "computeSeconds": compute,
            "uploadSeconds": round(began - uploading, 2), "downloadSeconds": round(time.monotonic() - receiving, 2),
            "loras": [lora.id for frame in frames for lora in frame.loras],
        }

    def batches(self, frames, maximum, on_batch):
        pending = deque(frames)
        tuners = {}
        single_next = set()
        while pending:
            key = pending[0].group
            tuner = tuners.setdefault(key, BatchTuner(maximum))
            compatible = [frame for frame in pending if frame.group == key]
            count = 1 if key in single_next else tuner.capacity(compatible, self.usage().get("vramFreeMiB"))
            single_next.discard(key)
            frames = compatible[:count]
            try:
                images, info = self.render(frames)
            except VastError as exc:
                on_batch(frames, {"error": str(exc)}, count)
                if count == 1 or not any(hint in str(exc).lower() for hint in RETRYABLE_BATCH):
                    raise
                if "studio_batch_shape" in str(exc).lower():
                    single_next.add(key)
                else:
                    tuner.failure(count)
                continue
            tuner.success(count, info["seconds"], maximum)
            on_batch(frames, info, count)
            for frame, image in zip(frames, images, strict=True):
                pending.remove(frame)
                yield frame, image
