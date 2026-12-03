import uuid
import io
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from .config import settings
from .database import (
    get_analysis,
    initialize_database,
    list_analyses,
    save_analysis,
    update_analysis_result,
)
from .imaging import ImageValidationError, load_image, validate_image_bytes
from .models import analyze_change, analyze_semantic_change, models
from .qa import answer_question
from .reporting import create_report

app = FastAPI(
    title="SatQuery AI API",
    description="Evidence-oriented satellite and aerial image analysis API.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    analysis_id: str
    question: str = Field(min_length=1, max_length=1000)


@app.on_event("startup")
def startup() -> None:
    settings.resolve(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    initialize_database()


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "models": models.status()}


@app.post("/api/analyze")
def analyze(
    file: UploadFile = File(...),
    run_detection: bool = Form(True),
    run_segmentation: bool = Form(True),
) -> dict[str, Any]:
    content = _read_upload(file)
    try:
        validate_image_bytes(file.filename or "", content)
    except ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    analysis_id = str(uuid.uuid4())
    suffix = Path(file.filename or "image").suffix.lower()
    image_path = settings.resolve(settings.upload_dir) / f"{analysis_id}{suffix}"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(content)
    try:
        image, metadata = load_image(image_path)
    except Exception as exc:
        image_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Image could not be decoded: {exc}") from exc

    detection = models.detect(image) if run_detection else {"available": False, "skipped": True, "detections": []}
    segmentation = models.segment(image) if run_segmentation else {"available": False, "skipped": True}
    result: dict[str, Any] = {
        "id": analysis_id,
        "filename": file.filename,
        "metadata": metadata,
        "detection": detection,
        "segmentation": segmentation,
        "summary": {
            "detection_count": len(detection.get("detections", [])),
            "dominant_land_cover": _dominant_category(segmentation),
        },
        "status": {
            "detection": "complete" if detection.get("available") else "unavailable",
            "segmentation": "complete" if segmentation.get("available") else "unavailable",
        },
    }
    result["created_at"] = save_analysis(analysis_id, file.filename or image_path.name, str(image_path), result)
    return result


@app.post("/api/preview")
def preview_image(file: UploadFile = File(...)) -> Response:
    content = _read_upload(file)
    try:
        validate_image_bytes(file.filename or "", content)
        image = _decode_bytes(file.filename or "", content)
    except ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Image could not be decoded: {exc}") from exc
    stream = io.BytesIO()
    Image.fromarray(image).save(stream, format="PNG")
    return Response(content=stream.getvalue(), media_type="image/png")


@app.post("/api/change-detection")
def compare_images(
    before: UploadFile = File(...),
    after: UploadFile = File(...),
    analysis_id: str | None = Form(None),
    include_semantic: bool = Form(False),
) -> dict[str, Any]:
    before_content = _read_upload(before)
    after_content = _read_upload(after)
    try:
        validate_image_bytes(before.filename or "", before_content)
        validate_image_bytes(after.filename or "", after_content)
        before_image = _decode_bytes(before.filename or "", before_content)
        after_image = _decode_bytes(after.filename or "", after_content)
    except ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Image pair could not be decoded: {exc}") from exc
    change = analyze_change(before_image, after_image)
    if include_semantic:
        change["semantic_change"] = analyze_semantic_change(before_image, after_image)
    if analysis_id:
        analysis = get_analysis(analysis_id)
        if analysis is None:
            raise HTTPException(status_code=404, detail="Analysis not found.")
        stored_result = analysis["result"]
        stored_result["change"] = change
        stored_result.setdefault("status", {})["change_detection"] = "complete"
        stored_result.setdefault("summary", {})["change_percentage"] = change["change_percentage"]
        semantic = change.get("semantic_change", {})
        if semantic.get("available"):
            stored_result["summary"]["semantic_categories_changed"] = len(
                semantic.get("category_changes", [])
            )
        update_analysis_result(analysis_id, stored_result)
    return change


@app.post("/api/ask")
def ask(request: AskRequest) -> dict[str, Any]:
    analysis = get_analysis(request.analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return answer_question(request.question, analysis["result"])


@app.get("/api/history")
def history(limit: int = 30) -> dict[str, Any]:
    return {"items": list_analyses(max(1, min(limit, 100)))}


@app.get("/api/analysis/{analysis_id}")
def analysis_detail(analysis_id: str) -> dict[str, Any]:
    analysis = get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return analysis["result"]


@app.get("/api/image/{analysis_id}")
def analysis_image(analysis_id: str) -> Response:
    analysis = get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    try:
        image, _ = load_image(Path(analysis["image_path"]))
        stream = io.BytesIO()
        Image.fromarray(image).save(stream, format="PNG")
        return Response(content=stream.getvalue(), media_type="image/png")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Stored image could not be decoded: {exc}") from exc


@app.get("/api/report/{analysis_id}")
def report(analysis_id: str) -> Response:
    analysis = get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    pdf_bytes = create_report(
        analysis["filename"], Path(analysis["image_path"]), analysis["result"]
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="satquery-{analysis_id[:8]}.pdf"'},
    )


def _read_upload(upload: UploadFile) -> bytes:
    content = upload.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Maximum upload size is {settings.max_upload_mb} MB.")
    return content


def _decode_bytes(filename: str, content: bytes):
    upload_dir = settings.resolve(settings.upload_dir)
    temp_path = upload_dir / f"tmp-{uuid.uuid4()}{Path(filename).suffix.lower()}"
    temp_path.write_bytes(content)
    try:
        image, _ = load_image(temp_path)
        return image
    finally:
        temp_path.unlink(missing_ok=True)


def _dominant_category(segmentation: dict[str, Any]) -> str | None:
    if not segmentation.get("available"):
        return None
    distribution = segmentation.get("distribution", {})
    if not distribution:
        return None
    return max(distribution, key=lambda category: distribution[category]["percentage"])


frontend_dist = Path(
    os.environ.get(
        "FRONTEND_DIST_DIR",
        str(settings.data_root.parent / "frontend" / "dist"),
    )
)
if frontend_dist.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=str(frontend_dist), html=True),
        name="frontend",
    )
