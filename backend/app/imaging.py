import io
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
MAX_DIMENSION = 1536


class ImageValidationError(ValueError):
    pass


def validate_image_bytes(filename: str, content: bytes) -> None:
    if not filename or Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ImageValidationError("Supported formats are JPG, PNG, and TIFF/GeoTIFF.")
    if not content:
        raise ImageValidationError("The uploaded file is empty.")
    suffix = Path(filename).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png"}:
        try:
            with Image.open(io.BytesIO(content)) as image:
                image.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise ImageValidationError("The file is not a valid image.") from exc
    else:
        try:
            import rasterio

            with rasterio.MemoryFile(content) as memory_file:
                with memory_file.open() as dataset:
                    if dataset.count < 1:
                        raise ImageValidationError("The TIFF contains no image bands.")
        except ImportError:
            try:
                with Image.open(io.BytesIO(content)) as image:
                    image.verify()
            except (UnidentifiedImageError, OSError) as exc:
                raise ImageValidationError(
                    "Cannot read this TIFF. Install Rasterio to enable TIFF support."
                ) from exc
        except (OSError, ValueError) as exc:
            raise ImageValidationError("The TIFF file could not be decoded.") from exc


def load_image(path: Path) -> tuple[np.ndarray, dict[str, Any]]:
    suffix = path.suffix.lower()
    geo_metadata: dict[str, Any] = {}
    if suffix in {".tif", ".tiff"}:
        try:
            import rasterio

            with rasterio.open(path) as dataset:
                band_indexes = list(range(1, min(dataset.count, 3) + 1))
                data = dataset.read(band_indexes)
                geo_metadata = {
                    "crs": str(dataset.crs) if dataset.crs else None,
                    "bounds": list(dataset.bounds),
                    "transform": list(dataset.transform)[:6],
                    "band_count": dataset.count,
                    "dtype": dataset.dtypes[0] if dataset.dtypes else None,
                }
                if data.shape[0] == 1:
                    data = np.repeat(data, 3, axis=0)
                elif data.shape[0] == 2:
                    data = np.concatenate((data, data[:1]), axis=0)
                image = np.moveaxis(data[:3], 0, -1)
                image = _normalize_to_uint8(image)
        except ImportError:
            with Image.open(path) as source:
                image = np.asarray(source.convert("RGB"))
    else:
        with Image.open(path) as source:
            image = np.asarray(source.convert("RGB"))

    height, width = image.shape[:2]
    original_size = [int(width), int(height)]
    if max(width, height) > MAX_DIMENSION:
        scale = MAX_DIMENSION / max(width, height)
        image = np.asarray(
            Image.fromarray(image).resize(
                (max(1, round(width * scale)), max(1, round(height * scale))),
                Image.Resampling.LANCZOS,
            )
        )
    metadata = {
        "width": original_size[0],
        "height": original_size[1],
        "processed_width": int(image.shape[1]),
        "processed_height": int(image.shape[0]),
        "format": suffix.lstrip(".").upper(),
        **geo_metadata,
    }
    return np.ascontiguousarray(image), metadata


def _normalize_to_uint8(array: np.ndarray) -> np.ndarray:
    if array.dtype == np.uint8:
        return array
    array = array.astype(np.float32)
    normalized = np.zeros_like(array, dtype=np.uint8)
    for band in range(array.shape[2]):
        values = array[:, :, band]
        low, high = np.nanpercentile(values, [2, 98])
        if high > low:
            normalized[:, :, band] = np.clip((values - low) * (255.0 / (high - low)), 0, 255)
    return normalized
