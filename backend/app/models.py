import base64
import io
import os
import threading
from collections import Counter, defaultdict
from typing import Any

import numpy as np
from PIL import Image

from .config import settings

CATEGORY_RULES = {
    "water": ("water", "sea", "river", "lake", "ocean", "wetland", "pool"),
    "vegetation": ("tree", "grass", "plant", "forest", "field", "vegetation", "flower", "palm"),
    "building": ("building", "house", "skyscraper", "roof", "shop", "wall", "church", "warehouse"),
    "road": ("road", "street", "highway", "path", "runway", "sidewalk", "track"),
    "barren": ("sand", "rock", "soil", "earth", "desert", "mountain", "gravel"),
}
COLORS = {
    "water": (39, 130, 224),
    "vegetation": (59, 166, 96),
    "building": (226, 91, 83),
    "road": (241, 174, 67),
    "barren": (181, 151, 105),
    "other": (154, 164, 178),
}


class InferenceModels:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._detector = None
        self._segmenter = None
        self._detector_error: str | None = None
        self._segmenter_error: str | None = None

    def status(self) -> dict[str, Any]:
        return {
            "detection": self._capability_status(
                self._detector, self._detector_error, settings.detection_model_path
            ),
            "segmentation": self._capability_status(
                self._segmenter, self._segmenter_error, settings.segmentation_model_id
            ),
            "change_detection": {
                "available": True,
                "type": "OpenCV pixel differencing",
                "note": "Pixel-change analysis only; requires co-registered, comparable imagery.",
            },
            "question_answering": {
                "available": True,
                "type": "Evidence-grounded rules",
                "note": "Answers use computed analysis evidence; no generative model is used.",
            },
        }

    @staticmethod
    def _capability_status(model: Any, error: str | None, identifier: str) -> dict[str, Any]:
        if model is not None:
            return {"available": True, "model": identifier, "loaded": True}
        return {
            "available": error is None,
            "model": identifier,
            "loaded": False,
            "error": error,
            "note": "Model initializes on first analysis request." if error is None else None,
        }

    def detect(self, image: np.ndarray) -> dict[str, Any]:
        detector = self._load_detector()
        if detector is None:
            return {"available": False, "error": self._detector_error, "detections": []}
        try:
            prediction = detector.predict(image, verbose=False)[0]
            names = prediction.names
            boxes = prediction.boxes
            detections = []
            counts: Counter[str] = Counter()
            if boxes is not None:
                for box in boxes:
                    class_id = int(box.cls.item())
                    label = str(names[class_id])
                    confidence = float(box.conf.item())
                    coordinates = [round(float(value), 2) for value in box.xyxy[0].tolist()]
                    detections.append(
                        {"label": label, "confidence": round(confidence, 4), "box": coordinates}
                    )
                    counts[label] += 1
            return {
                "available": True,
                "model": settings.detection_model_path,
                "supported_labels": (
                    [str(label) for label in names.values()]
                    if isinstance(names, dict)
                    else [str(label) for label in names]
                ),
                "detections": detections,
                "counts": dict(counts),
            }
        except Exception as exc:
            return {"available": False, "error": f"Inference failed: {exc}", "detections": []}

    def segment(self, image: np.ndarray) -> dict[str, Any]:
        segmenter = self._load_segmenter()
        if segmenter is None:
            return {"available": False, "error": self._segmenter_error}
        try:
            import torch
            processor = segmenter["processor"]
            model = segmenter["model"]
            inputs = processor(images=Image.fromarray(image), return_tensors="pt")
            model_device = next(model.parameters()).device
            inputs = {key: value.to(model_device) for key, value in inputs.items()}
            with torch.inference_mode():
                logits = model(**inputs).logits
                probabilities = torch.softmax(
                    torch.nn.functional.interpolate(
                        logits,
                        size=(image.shape[0], image.shape[1]),
                        mode="bilinear",
                        align_corners=False,
                    ),
                    dim=1,
                )[0]
            labels = probabilities.argmax(dim=0).cpu().numpy()
            confidence_map = probabilities.max(dim=0).values.cpu().numpy()
            id_to_label = model.config.id2label
            categories = np.full(labels.shape, "other", dtype=object)
            for class_id, label_name in id_to_label.items():
                category = map_category(str(label_name))
                categories[labels == int(class_id)] = category
            distribution = {}
            for category in ("building", "vegetation", "water", "road", "barren", "other"):
                selected = categories == category
                pixels = int(selected.sum())
                if pixels:
                    distribution[category] = {
                        "pixels": pixels,
                        "percentage": round(100.0 * pixels / categories.size, 2),
                        "mean_confidence": round(float(confidence_map[selected].mean()), 4),
                    }
            mask = _colorize(categories)
            return {
                "available": True,
                "model": settings.segmentation_model_id,
                "distribution": distribution,
                "mask_base64": _png_base64(mask),
            }
        except Exception as exc:
            return {"available": False, "error": f"Inference failed: {exc}"}

    def _load_detector(self):
        if self._detector is not None or self._detector_error is not None:
            return self._detector
        with self._lock:
            if self._detector is not None or self._detector_error is not None:
                return self._detector
            try:
                from ultralytics import YOLO

                self._detector = YOLO(settings.detection_model_path)
            except Exception as exc:
                self._detector_error = f"Model unavailable: {exc}"
        return self._detector

    def _load_segmenter(self):
        if self._segmenter is not None or self._segmenter_error is not None:
            return self._segmenter
        with self._lock:
            if self._segmenter is not None or self._segmenter_error is not None:
                return self._segmenter
            try:
                os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "30")
                import torch
                from transformers import AutoImageProcessor, SegformerForSemanticSegmentation

                model_id = settings.segmentation_model_id
                processor = AutoImageProcessor.from_pretrained(model_id)
                model = SegformerForSemanticSegmentation.from_pretrained(model_id)
                model.eval()
                if torch.cuda.is_available():
                    model.to("cuda")
                self._segmenter = {"processor": processor, "model": model}
            except Exception as exc:
                self._segmenter_error = f"Model unavailable: {exc}"
        return self._segmenter


def map_category(label: str) -> str:
    normalized = label.lower().replace("_", " ")
    for category, terms in CATEGORY_RULES.items():
        if any(term in normalized for term in terms):
            return category
    return "other"


def analyze_change(before: np.ndarray, after: np.ndarray) -> dict[str, Any]:
    import cv2

    height = min(before.shape[0], after.shape[0], 1024)
    width = min(before.shape[1], after.shape[1], 1024)
    before_resized = cv2.resize(before, (width, height), interpolation=cv2.INTER_AREA)
    after_resized = cv2.resize(after, (width, height), interpolation=cv2.INTER_AREA)
    before_gray = cv2.cvtColor(before_resized, cv2.COLOR_RGB2GRAY)
    after_gray = cv2.cvtColor(after_resized, cv2.COLOR_RGB2GRAY)
    difference = cv2.absdiff(before_gray, after_gray)
    threshold = 30
    changed = difference >= threshold
    overlay = after_resized.copy()
    overlay[changed] = (255, 56, 70)
    return {
        "available": True,
        "method": "OpenCV absolute grayscale pixel difference",
        "threshold": threshold,
        "changed_pixels": int(changed.sum()),
        "total_pixels": int(changed.size),
        "change_percentage": round(float(changed.mean() * 100), 2),
        "width": width,
        "height": height,
        "overlay_base64": _png_base64(overlay),
        "warning": "Not semantic change detection. Images must be co-registered and radiometrically comparable.",
    }


def analyze_semantic_change(before: np.ndarray, after: np.ndarray) -> dict[str, Any]:
    import cv2

    height = min(before.shape[0], after.shape[0], 1024)
    width = min(before.shape[1], after.shape[1], 1024)
    before_aligned = cv2.resize(before, (width, height), interpolation=cv2.INTER_AREA)
    after_aligned = cv2.resize(after, (width, height), interpolation=cv2.INTER_AREA)
    before_result = models.segment(before_aligned)
    after_result = models.segment(after_aligned)
    if not before_result.get("available") or not after_result.get("available"):
        error = before_result.get("error") or after_result.get("error") or "Segmentation unavailable."
        return {"available": False, "error": error}

    before_distribution = before_result.get("distribution", {})
    after_distribution = after_result.get("distribution", {})
    changes = []
    for category in ("building", "vegetation", "water", "road", "barren", "other"):
        before_percentage = before_distribution.get(category, {}).get("percentage", 0.0)
        after_percentage = after_distribution.get(category, {}).get("percentage", 0.0)
        delta = round(after_percentage - before_percentage, 2)
        if delta:
            changes.append(
                {
                    "category": category,
                    "before_percentage": before_percentage,
                    "after_percentage": after_percentage,
                    "change_percentage_points": delta,
                }
            )
    return {
        "available": True,
        "model": settings.segmentation_model_id,
        "category_changes": changes,
        "warning": "Category-area differences are model estimates, not proof of construction or cause. Registration and sensor differences can affect results.",
    }


def _colorize(categories: np.ndarray) -> np.ndarray:
    result = np.zeros((*categories.shape, 3), dtype=np.uint8)
    for category, color in COLORS.items():
        result[categories == category] = color
    return result


def _png_base64(image: np.ndarray) -> str:
    stream = io.BytesIO()
    Image.fromarray(image.astype(np.uint8)).save(stream, format="PNG")
    return base64.b64encode(stream.getvalue()).decode("ascii")


models = InferenceModels()
