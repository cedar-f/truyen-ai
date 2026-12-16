"""A versioned, story-local reference for drawing style, separate from the cast."""
from hashlib import sha256

from PIL import Image, UnidentifiedImageError

from .store import StoryError, read_json, write_bytes, write_json


def _record(run):
    return run.store.story_dir(run.story_id) / "studio" / "style-reference.json"


def load_style(run, *, background=False):
    record = _record(run)
    if not record.is_file():
        return None
    sample = read_json(record)
    crop = sample.pop("background_crop", None)
    if background and crop:
        return {"role": "style", "name": "Nét vẽ và bảng màu cho nền", **crop}
    return sample


def set_background_crop(run, box):
    """Keep a clean region of the chosen style sheet without changing its identity."""
    from io import BytesIO
    with run.store.lock(run.story_id, timeout=3):
        sample = load_style(run)
        if not sample:
            raise StoryError("Cần mẫu phong cách gốc trước khi chọn vùng tham chiếu nền.")
        if box is not None:
            with Image.open(run.store.asset(sample["file"])) as source:
                left, top, right, bottom = box
                if not (0 <= left < right <= source.width and 0 <= top < bottom <= source.height):
                    raise StoryError("Vùng tham chiếu nằm ngoài ảnh phong cách.")
                output = BytesIO()
                source.crop(box).save(output, "PNG")
            data = output.getvalue()
            version = sha256(data).hexdigest()
            path = _record(run).parent.parent / "design-assets" / ("style-set-" + version[:20] + ".png")
            write_bytes(path, data)
            sample["background_crop"] = {"file": run.store.relative(path), "version": version}
        write_json(_record(run), sample)


def style_hash(run):
    return (load_style(run) or {}).get("version", "")


def set_style_reference(run, source, *, character=""):
    if character:
        from .design_library import chapter_cast
        if character not in chapter_cast(run):
            raise StoryError("Chọn nhân vật có trong chương để gắn ảnh gốc.")
    with run.store.lock(run.story_id, timeout=3):
        path = _record(run)
        if source is None:
            path.unlink(missing_ok=True)
            return
        try:
            with Image.open(source) as image:
                suffix = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}.get(image.format)
                if not suffix or image.width * image.height > 40000000 or image.is_animated:
                    raise StoryError("Chọn ảnh tĩnh PNG, JPEG hoặc WebP tối đa 40 triệu điểm ảnh.")
                image.load()
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise StoryError("Không đọc được ảnh mẫu nét vẽ.") from exc
        data = source.read_bytes()
        version = sha256(data).hexdigest()
        destination = path.parent.parent / "design-assets" / ("style-" + version[:20] + suffix)
        write_bytes(destination, data)
        write_json(path, {**({"identity": character} if character else {}), "role": "style", "name": "Phong cách nét vẽ",
                          "file": run.store.relative(destination), "version": version})

def swatches(run, sample):
    """Derive local ink and colour swatches without preserving any human silhouette."""
    from io import BytesIO
    from random import Random
    from PIL import ImageOps

    if not sample or not run.store.asset(sample["file"]).is_file():
        return None
    key = sha256(("swatches-1/"+sample["version"]).encode()).hexdigest()
    target = _record(run).parent.parent/"design-assets"/("swatches-"+key[:20]+".png")
    if not target.exists():
        rng = Random(key)
        with Image.open(run.store.asset(sample["file"])) as raw:
            source = ImageOps.exif_transpose(raw).convert("RGB")
        # Each square spans at most 2% of the shorter side, randomly dispersed.
        side = max(1,min(32,min(source.size)//50))
        result = Image.new("RGB",(512,512))
        for x in range(0,512,32):
            for y in range(0,512,32):
                a = rng.randrange(source.width-side+1)
                b = rng.randrange(source.height-side+1)
                patch = source.crop((a,b,a+side,b+side))
                result.paste(patch.resize((32,32)),(x,y))
        data = BytesIO()
        result.save(data,"PNG")
        write_bytes(target,data.getvalue())
    return dict(file=run.store.relative(target),name="Bảng chất liệu, nét mực và màu",role="style",version=key)
