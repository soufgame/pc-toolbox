"""Conversion d'une image avec Pillow. Aucune dépendance à Tkinter."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageOps

try:  # support HEIC/HEIF facultatif
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_AVAILABLE = True
except Exception:  # absent ou bibliothèque native défaillante
    HEIF_AVAILABLE = False

# Format affiché -> (nom Pillow, extension)
_FORMATS: dict[str, tuple[str, str]] = {
    "JPG": ("JPEG", ".jpg"),
    "PNG": ("PNG", ".png"),
    "WEBP": ("WEBP", ".webp"),
    "BMP": ("BMP", ".bmp"),
    "TIFF": ("TIFF", ".tiff"),
    "ICO": ("ICO", ".ico"),
}
if HEIF_AVAILABLE:
    _FORMATS["HEIC"] = ("HEIF", ".heic")

OUTPUT_FORMATS: tuple[str, ...] = tuple(_FORMATS)
QUALITY_FORMATS: frozenset[str] = frozenset({"JPG", "WEBP", "HEIC"})
INPUT_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".ico"}
    | ({".heic", ".heif"} if HEIF_AVAILABLE else set())
)
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


@dataclass(frozen=True)
class ConvertOptions:
    """Réglages appliqués à chaque image."""

    output_format: str = "JPG"
    quality: int = 90
    background: tuple[int, int, int] = (255, 255, 255)
    max_width: Optional[int] = None

    def __post_init__(self) -> None:
        if self.output_format not in _FORMATS:
            raise ValueError(f"Format de sortie non pris en charge : {self.output_format}")
        if not 1 <= self.quality <= 100:
            raise ValueError("La qualité doit être comprise entre 1 et 100.")
        if self.max_width is not None and self.max_width < 1:
            raise ValueError("La largeur maximale doit être positive.")


@dataclass(frozen=True)
class ImageInfo:
    """Informations affichées dans la liste."""

    path: Path
    format: str
    width: int
    height: int
    size: int


def extension_for(output_format: str) -> str:
    return _FORMATS[output_format][1]


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in INPUT_EXTENSIONS


def get_image_info(path: Path) -> ImageInfo:
    """Lit l'en-tête de l'image (dimensions après orientation EXIF)."""
    with Image.open(path) as img:
        width, height = img.size
        if img.getexif().get(274) in (5, 6, 7, 8):
            width, height = height, width
        name = img.format or path.suffix.lstrip(".").upper()
    return ImageInfo(path, name, width, height, path.stat().st_size)


def has_alpha(img: Image.Image) -> bool:
    return img.mode in ("RGBA", "RGBa", "LA", "La", "PA") or "transparency" in img.info


def flatten(img: Image.Image, background: tuple[int, int, int]) -> Image.Image:
    """Aplatit la transparence sur un fond uni et renvoie une image RGB."""
    rgba = img.convert("RGBA")
    canvas = Image.new("RGB", rgba.size, background)
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    return canvas


def _normalize(img: Image.Image) -> Image.Image:
    """Ramène les modes particuliers à L, RGB ou RGBA."""
    if img.mode.startswith("I"):  # 16/32 bits : mise à l'échelle sur 8 bits
        return img.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    if has_alpha(img):
        return img.convert("RGBA")
    if img.mode in ("L", "RGB"):
        return img
    return img.convert("L" if img.mode == "1" else "RGB")


def resize_to_width(img: Image.Image, max_width: Optional[int]) -> Image.Image:
    """Réduit à la largeur maximale en gardant le ratio (jamais d'agrandissement)."""
    if max_width is None or img.width <= max_width:
        return img
    height = max(1, round(img.height * max_width / img.width))
    return img.resize((max_width, height), Image.Resampling.LANCZOS)


def _to_icon(img: Image.Image) -> Image.Image:
    """Centre l'image sur un carré transparent de 16 à 256 px."""
    icon = img.convert("RGBA")
    icon.thumbnail((256, 256), Image.Resampling.LANCZOS)
    side = max(16, icon.width, icon.height)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(icon, ((side - icon.width) // 2, (side - icon.height) // 2))
    return canvas


def convert_image(source: Path, destination: Path, options: ConvertOptions) -> None:
    """Convertit `source` vers `destination`, sans jamais écraser un fichier.

    Lève FileExistsError si la destination existe déjà.
    """
    fmt = options.output_format
    with Image.open(source) as original:
        source_mode = original.mode
        img = ImageOps.exif_transpose(original)
        img.load()

    exif = img.getexif().tobytes() if img.getexif() else b""
    icc = img.info.get("icc_profile")
    img = resize_to_width(_normalize(img), options.max_width)

    if fmt in ("JPG", "BMP") and img.mode == "RGBA":
        img = flatten(img, options.background)
    elif fmt == "ICO":
        img = _to_icon(img)

    params: dict[str, Any] = {}
    if fmt in QUALITY_FORMATS:
        params["quality"] = options.quality
    if fmt == "ICO":
        params["sizes"] = [(s, s) for s in ICO_SIZES if s <= img.width]
    # Le profil couleur n'est conservé que si l'espace colorimétrique n'a pas changé.
    if icc and source_mode in ("RGB", "RGBA") and fmt not in ("BMP", "ICO"):
        params["icc_profile"] = icc
    if fmt in ("JPG", "PNG", "WEBP") and exif and len(exif) < 65000:
        params["exif"] = exif
    img.info.pop("transparency", None)

    # Mode « x » : création exclusive, échoue si le fichier existe.
    with open(destination, "x+b") as handle:
        try:
            img.save(handle, format=_FORMATS[fmt][0], **params)
        except BaseException:
            handle.close()
            destination.unlink(missing_ok=True)  # pas de fichier partiel
            raise
