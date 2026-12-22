"""Secure photo / video handling.

* Files are validated by content (magic bytes + Pillow decode), never by the
client-supplied name or MIME type.
* Names are random UUIDs, so user input never reaches the filesystem path.
* Images are re-encoded (this strips EXIF/GPS data and any embedded payload),
scaled to a sane maximum and converted to responsive WebP/AVIF variants.
"""
import shutil
import subprocess
import uuid
from pathlib import Path

from flask import current_app
from markupsafe import Markup, escape
from PIL import Image, ImageOps

WIDTHS = (480, 960, 1600)
MAX_SIDE = 2000
IMAGE_TYPES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
VIDEO_EXTS = {".mp4": "video/mp4", ".webm": "video/webm"}


class UploadError(ValueError):
    pass


def upload_dir():
    return Path(current_app.config["UPLOAD_DIR"])


def _avif_ok():
    from PIL import features
    return features.check("avif")


def _sniff_video(head: bytes):
    if head[4:8] == b"ftyp":
        return ".mp4"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return ".webm"
    return None


def process_image_file(src_path, subdir="images", max_bytes=None):
    """Validate + re-encode an image on disk. Returns (relative_path, width, height, bytes)."""
    src_path = Path(src_path)
    size = src_path.stat().st_size
    limit = (max_bytes or current_app.config["MAX_IMAGE_MB"] * 1024 * 1024)
    if size > limit:
        raise UploadError(f"Image is too large (max {limit // (1024 * 1024)} MB).")
    try:
        with Image.open(src_path) as probe:
            fmt = probe.format
            probe.verify()
        if fmt not in IMAGE_TYPES:
            raise UploadError("Only JPEG, PNG or WebP images are allowed.")
        img = Image.open(src_path)
        Image.MAX_IMAGE_PIXELS = 60_000_000
        img = ImageOps.exif_transpose(img)  # honour orientation, then drop all metadata
        img.load()
    except UploadError:
        raise
    except Exception:
        raise UploadError("That file is not a valid image.")
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    img = img.convert("RGBA" if has_alpha else "RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    w, h = img.size
    name = uuid.uuid4().hex
    out_dir = upload_dir() / subdir
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = ".png" if has_alpha else ".jpg"
    main = out_dir / f"{name}{ext}"
    if has_alpha:
        img.save(main, "PNG", optimize=True)
    else:
        img.save(main, "JPEG", quality=85, optimize=True, progressive=True)
    for width in WIDTHS:
        if width >= w and width != WIDTHS[0]:
            continue
        target_w = min(width, w)
        variant = img if target_w == w else img.resize((target_w, max(1, round(h * target_w / w))), Image.LANCZOS)
        variant.save(out_dir / f"{name}-{width}.webp", "WEBP", quality=80, method=4)
        if _avif_ok():
            try:
                variant.save(out_dir / f"{name}-{width}.avif", "AVIF", quality=55)
            except Exception:
                pass
    return f"{subdir}/{name}{ext}", w, h, main.stat().st_size


def save_image(file_storage, subdir="images"):
    if not file_storage or not file_storage.filename:
        raise UploadError("No file selected.")
    tmp = upload_dir() / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    tmp_file = tmp / uuid.uuid4().hex
    file_storage.save(tmp_file)
    try:
        return process_image_file(tmp_file, subdir)
    finally:
        tmp_file.unlink(missing_ok=True)


def save_video(file_storage):
    if not file_storage or not file_storage.filename:
        raise UploadError("No file selected.")
    tmp = upload_dir() / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    tmp_file = tmp / uuid.uuid4().hex
    file_storage.save(tmp_file)
    try:
        return process_video_file(tmp_file)
    finally:
        tmp_file.unlink(missing_ok=True)


def process_video_file(src_path):
    src_path = Path(src_path)
    size = src_path.stat().st_size
    limit = current_app.config["MAX_VIDEO_MB"] * 1024 * 1024
    if size > limit:
        raise UploadError(f"Video is too large (max {limit // (1024 * 1024)} MB). Compress it first.")
    with open(src_path, "rb") as fh:
        ext = _sniff_video(fh.read(16))
    if not ext:
        raise UploadError("Only MP4 or WebM videos are allowed.")
    name = uuid.uuid4().hex
    out_dir = upload_dir() / "videos"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{name}{ext}"
    shutil.copyfile(src_path, dest)
    poster = ""
    if shutil.which("ffmpeg"):  # optional: grab a poster frame for faster loading
        p = out_dir / f"{name}-poster.jpg"
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", str(dest),
                "-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "4", str(p)],
                timeout=60, check=True)
            if p.exists():
                poster = f"videos/{p.name}"
        except Exception:
            pass
    return f"videos/{dest.name}", poster, dest.stat().st_size


def delete_files(rel):
    """Remove a stored upload and all of its generated variants."""
    if not rel:
        return
    base = upload_dir()
    p = (base / rel).resolve()
    if base.resolve() not in p.parents:
        return
    stem = p.with_suffix("").name
    for f in p.parent.glob(f"{stem}*"):
        if f.name == p.name or f.name.startswith(stem + "-"):
            f.unlink(missing_ok=True)


# --- template helpers -------------------------------------------------------------------------
def media_url(rel):
    from flask import url_for
    return url_for("public.uploads", path=rel) if rel else ""


def _variant_set(rel, ext):
    stem = rel.rsplit(".", 1)[0]
    d = upload_dir()
    items = []
    for w in WIDTHS:
        if (d / f"{stem}-{w}.{ext}").exists():
            items.append((w, f"{stem}-{w}.{ext}"))
    return items


def picture(rel, alt="", cls="", sizes="100vw", lazy=True, style="", width=None, height=None, eager=False):
    """Responsive <picture> (AVIF → WebP → original) with lazy loading."""
    if not rel:
        return Markup("")
    from flask import url_for
    u = lambda p: url_for("public.uploads", path=p)
    parts = ["<picture>"]
    for ext, mime in (("avif", "image/avif"), ("webp", "image/webp")):
        vs = _variant_set(rel, ext)
        if vs:
            srcset = ", ".join(f"{u(p)} {w}w" for w, p in vs)
            parts.append(f'<source type="{mime}" srcset="{srcset}" sizes="{escape(sizes)}">')
    attrs = [f'src="{u(rel)}"', f'alt="{escape(alt)}"']
    if cls:
        attrs.append(f'class="{escape(cls)}"')
    if style:
        attrs.append(f'style="{escape(style)}"')
    if width and height:
        attrs.append(f'width="{int(width)}" height="{int(height)}"')
    attrs.append('decoding="async"')
    if not eager and lazy:
        attrs.append('loading="lazy"')
    parts.append(f"<img {' '.join(attrs)}>")
    parts.append("</picture>")
    return Markup("".join(parts))


def best_url(rel, width=960):
    """URL of the most suitable raster variant (used for og:image & CSS backgrounds)."""
    if not rel:
        return ""
    return media_url(rel)
