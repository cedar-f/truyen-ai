"""Composite local edits inside a normalized repair region."""

from io import BytesIO

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from .store import StoryError

MASK_COORDINATES = 1000


def mask_box(value):
    if value in (None, [], ()):
        return None
    if isinstance(value, (tuple, list)) and len(value) == 4 and all(type(n) is int for n in value):
        x0, y0, x1, y1 = value
        if 0 <= x0 < x1 <= MASK_COORDINATES and 0 <= y0 < y1 <= MASK_COORDINATES:
            return tuple(value)
    raise StoryError("Vùng sửa cần bốn tọa độ từ 0 đến 1000, theo thứ tự trái, trên, phải, dưới.")


def repair_crop(source, box):
    with Image.open(source) as image:
        alpha = "A" in image.getbands() or "transparency" in image.info
        source = ImageOps.exif_transpose(image).convert("RGBA" if alpha else "RGB")
    width, height = source.size
    x0, y0, x1, y1 = box
    x0, y0 = x0 * width // MASK_COORDINATES, y0 * height // MASK_COORDINATES
    x1 = (x1 * width + MASK_COORDINATES - 1) // MASK_COORDINATES
    y1 = (y1 * height + MASK_COORDINATES - 1) // MASK_COORDINATES
    padding = max(32, round(max(x1 - x0, y1 - y0) * 0.45))
    left, top = max(0, x0 - padding), max(0, y0 - padding)
    area = (left, top, min(width, x1 + padding), min(height, y1 + padding))
    original = source.crop(area)
    mask = Image.new("L", original.size)
    ImageDraw.Draw(mask).rectangle((x0 - left, y0 - top, x1 - left - 1, y1 - top - 1), fill=255)
    radius = min(12, min(x1 - x0, y1 - y0) / 8)
    # A blurred binary mask is still ~50% opaque on the boundary. Remap
    # its inside half to 0..255 so clipping cannot leave a rectangular seam.
    blurred = mask.filter(ImageFilter.GaussianBlur(radius))
    feather = blurred.point(lambda opacity: max(0, 2 * opacity - 255))
    mask = ImageChops.multiply(mask, feather)
    return source, original, area, mask


def stitch_crop(crop, data):
    source, original, area, mask = crop
    with Image.open(BytesIO(data)) as edited:
        replacement = edited.convert(source.mode).resize(original.size, Image.Resampling.LANCZOS)
    if source.mode == "RGBA":
        replacement.putalpha(original.getchannel("A"))
    source.paste(Image.composite(replacement, original, mask), area[:2])
    output = BytesIO()
    source.save(output, "PNG")
    return output.getvalue()
