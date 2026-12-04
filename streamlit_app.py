import base64
import hashlib
import tempfile
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image, ImageDraw

from backend.app.config import settings
from backend.app.imaging import ImageValidationError, load_image, validate_image_bytes
from backend.app.models import analyze_change, analyze_semantic_change, models
from backend.app.qa import answer_question
from backend.app.reporting import create_report


st.set_page_config(
    page_title="SatQuery AI",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1440px;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128, 128, 128, .18);}
    .satquery-subtitle {color: #8993a5; margin-top: -.5rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.session_state.setdefault("analysis", None)
st.session_state.setdefault("history", [])
st.session_state.setdefault("upload_digest", None)
st.session_state.setdefault("change_result", None)


def decode_upload(upload) -> tuple[np.ndarray, dict, bytes]:
    content = upload.getvalue()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise ValueError(f"Maximum upload size is {settings.max_upload_mb} MB.")
    validate_image_bytes(upload.name, content)
    with tempfile.NamedTemporaryFile(
        suffix=Path(upload.name).suffix.lower(),
        delete=False,
    ) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    try:
        image, metadata = load_image(temporary_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return image, metadata, content


def detection_overlay(image: np.ndarray, detection: dict) -> Image.Image:
    overlay = Image.fromarray(image.copy())
    draw = ImageDraw.Draw(overlay)
    for item in detection.get("detections", []):
        x1, y1, x2, y2 = item["box"]
        draw.rectangle((x1, y1, x2, y2), outline=(255, 72, 81), width=3)
        draw.text(
            (x1, max(0, y1 - 16)),
            f'{item["label"]} {item["confidence"]:.0%}',
            fill=(255, 255, 255),
            stroke_width=2,
            stroke_fill=(20, 25, 35),
        )
    return overlay


def image_from_base64(encoded: str) -> Image.Image:
    with Image.open(BytesIO(base64.b64decode(encoded))) as image:
        return image.copy()


def render_analysis(analysis: dict) -> None:
    detection = analysis["detection"]
    segmentation = analysis["segmentation"]
    metadata = analysis["metadata"]

    metric_columns = st.columns(3)
    metric_columns[0].metric("Image dimensions", f'{metadata["width"]} × {metadata["height"]}')
    metric_columns[1].metric(
        "Detected objects",
        str(analysis["summary"]["detection_count"])
        if detection.get("available")
        else "Unavailable",
    )
    metric_columns[2].metric(
        "Dominant mapped class",
        analysis["summary"]["dominant_land_cover"] or "Unavailable",
    )

    image_columns = st.columns(2)
    with image_columns[0]:
        st.subheader("Source image")
        st.image(analysis["image"], use_container_width=True)
    with image_columns[1]:
        if detection.get("available"):
            st.subheader("Object detections")
            st.image(detection_overlay(analysis["image"], detection), use_container_width=True)
        elif segmentation.get("available"):
            st.subheader("Land-cover segmentation")
            st.image(image_from_base64(segmentation["mask_base64"]), use_container_width=True)
        else:
            st.subheader("Visual evidence")
            st.info("No inference overlay is available for this analysis.")

    with st.expander("Image metadata"):
        st.json(metadata)

    result_columns = st.columns(2)
    with result_columns[0]:
        st.subheader("Object counts")
        if detection.get("available"):
            counts = detection.get("counts", {})
            if counts:
                st.bar_chart(counts)
            else:
                st.caption("The detector returned no objects above its model threshold.")
        else:
            st.warning(detection.get("error", "Object detection was not run."))

    with result_columns[1]:
        st.subheader("Estimated land-cover distribution")
        if segmentation.get("available"):
            distribution = segmentation.get("distribution", {})
            if distribution:
                st.bar_chart(
                    {
                        category: values["percentage"]
                        for category, values in distribution.items()
                    }
                )
                st.dataframe(
                    [
                        {
                            "Category": category,
                            "Image area (%)": values["percentage"],
                            "Mean confidence": values["mean_confidence"],
                        }
                        for category, values in distribution.items()
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
                st.image(image_from_base64(segmentation["mask_base64"]), caption="Color-coded mask")
            else:
                st.caption("No mapped categories were returned.")
        else:
            st.warning(segmentation.get("error", "Segmentation was not run."))

    st.subheader("Ask about this image")
    question = st.text_input(
        "Question",
        placeholder="What objects are visible? How much vegetation is present?",
        max_chars=1000,
        key="analysis_question",
    )
    if st.button("Ask SatQuery", disabled=not question.strip(), key="ask_analysis"):
        answer = answer_question(question, analysis)
        if answer["available"]:
            st.success(answer["answer"])
            st.caption(f'Evidence source: {answer["evidence"]["source"]}')
        else:
            st.info(answer["answer"])

    if st.button("Prepare PDF report", key="prepare_report"):
        temporary_path = None
        try:
            suffix = Path(analysis["filename"]).suffix.lower()
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temporary:
                temporary.write(analysis["content"])
                temporary_path = Path(temporary.name)
            pdf_bytes = create_report(analysis["filename"], temporary_path, analysis)
            st.session_state["report_bytes"] = pdf_bytes
        except Exception as exc:
            st.error(f"Could not create the report: {exc}")
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
    if st.session_state.get("report_bytes"):
        st.download_button(
            "Download PDF report",
            data=st.session_state["report_bytes"],
            file_name=f'satquery-{analysis["id"][:8]}.pdf',
            mime="application/pdf",
            key="download_report",
        )


def analyze_page() -> None:
    st.title("Satellite image analysis")
    st.markdown(
        '<p class="satquery-subtitle">Upload imagery to run model-backed analysis and inspect evidence.</p>',
        unsafe_allow_html=True,
    )
    upload = st.file_uploader(
        "Satellite or aerial image",
        type=["jpg", "jpeg", "png", "tif", "tiff"],
        help=f"JPG, PNG, TIFF, or GeoTIFF; maximum {settings.max_upload_mb} MB.",
    )
    if upload is None:
        st.info("Upload an image to begin. GeoTIFF metadata is shown when Rasterio can read it.")
        return

    digest = hashlib.sha256(upload.getvalue()).hexdigest()
    if digest != st.session_state["upload_digest"]:
        st.session_state["upload_digest"] = digest
        st.session_state["analysis"] = None
        st.session_state["change_result"] = None
        st.session_state.pop("report_bytes", None)

    options = st.columns(2)
    run_detection = options[0].checkbox("Run object detection (YOLOv8)", value=True)
    run_segmentation = options[1].checkbox(
        "Run semantic segmentation (downloads model on first use)",
        value=False,
    )
    if st.button("Analyze image", type="primary"):
        try:
            with st.spinner("Validating and preparing the image…"):
                image, metadata, content = decode_upload(upload)
            detection = {"available": False, "skipped": True, "detections": []}
            segmentation = {"available": False, "skipped": True}
            if run_detection:
                with st.spinner("Running object detection…"):
                    detection = models.detect(image)
            if run_segmentation:
                with st.spinner("Loading and running semantic segmentation…"):
                    segmentation = models.segment(image)

            analysis_id = str(uuid.uuid4())
            result = {
                "id": analysis_id,
                "filename": upload.name,
                "metadata": metadata,
                "detection": detection,
                "segmentation": segmentation,
                "summary": {
                    "detection_count": len(detection.get("detections", [])),
                    "dominant_land_cover": None,
                },
                "status": {
                    "detection": "complete" if detection.get("available") else "unavailable",
                    "segmentation": "complete" if segmentation.get("available") else "unavailable",
                },
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            distribution = segmentation.get("distribution", {})
            if segmentation.get("available") and distribution:
                result["summary"]["dominant_land_cover"] = max(
                    distribution,
                    key=lambda category: distribution[category]["percentage"],
                )
            result["image"] = image
            result["content"] = content
            st.session_state["analysis"] = result
            st.session_state["report_bytes"] = None
            st.session_state["history"].insert(
                0,
                {
                    "id": analysis_id,
                    "filename": upload.name,
                    "created_at": result["created_at"],
                    "detection_count": result["summary"]["detection_count"],
                },
            )
            st.session_state["history"] = st.session_state["history"][:20]
        except (ImageValidationError, ValueError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Analysis failed: {exc}")

    analysis = st.session_state.get("analysis")
    if analysis:
        render_analysis(analysis)


def compare_page() -> None:
    st.title("Change detection")
    st.caption(
        "Pixel differences are not semantic change detection. Use co-registered images "
        "with comparable sensors and lighting."
    )
    before_upload = st.file_uploader(
        "Earlier image",
        type=["jpg", "jpeg", "png", "tif", "tiff"],
        key="before_upload",
    )
    after_upload = st.file_uploader(
        "Later image",
        type=["jpg", "jpeg", "png", "tif", "tiff"],
        key="after_upload",
    )
    include_semantic = st.checkbox(
        "Also compare segmentation class-area estimates (slower; downloads model on first use)",
        value=False,
    )

    if st.button(
        "Compare images",
        type="primary",
        disabled=before_upload is None or after_upload is None,
    ):
        try:
            with st.spinner("Validating and comparing imagery…"):
                before, _, _ = decode_upload(before_upload)
                after, _, _ = decode_upload(after_upload)
                change = analyze_change(before, after)
                if include_semantic:
                    change["semantic_change"] = analyze_semantic_change(before, after)
            st.session_state["change_result"] = change
            if st.session_state.get("analysis"):
                st.session_state["analysis"]["change"] = change
        except (ImageValidationError, ValueError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Image comparison failed: {exc}")

    change = st.session_state.get("change_result")
    if change:
        st.metric("Pixels marked as changed", f'{change["change_percentage"]:.2f}%')
        st.image(image_from_base64(change["overlay_base64"]), caption="Changed pixels highlighted in red")
        st.warning(change["warning"])
        semantic = change.get("semantic_change", {})
        if semantic:
            if semantic.get("available"):
                st.subheader("Estimated land-cover area changes")
                st.dataframe(semantic.get("category_changes", []), hide_index=True)
                st.warning(semantic["warning"])
            else:
                st.warning(semantic.get("error", "Semantic change analysis is unavailable."))


def model_status_page() -> None:
    st.title("Models and limitations")
    st.caption(
        "Models initialize on demand. A model is reported unavailable if its weights or dependencies cannot be loaded."
    )
    st.json(models.status())
    st.markdown(
        """
        - **Object detection:** Ultralytics YOLOv8n pretrained on COCO; categories are limited to its supported labels.
        - **Segmentation:** Hugging Face SegFormer B0 pretrained/fine-tuned on ADE20K. Its broad land-cover mapping is an estimate and is not satellite-domain validated.
        - **Change comparison:** OpenCV pixel differencing; not semantic construction or land-use detection.
        - **Question answering:** evidence-grounded rules over computed outputs; no generative model or fabricated prediction is used.
        - This project performs inference only; no model training or fine-tuning is performed here.
        """
    )


def history_page() -> None:
    st.title("Session history")
    history = st.session_state.get("history", [])
    if history:
        st.dataframe(history, hide_index=True, use_container_width=True)
    else:
        st.info("Analyses from this browser session will appear here. Streamlit Community Cloud does not provide durable local file storage.")


with st.sidebar:
    st.title("🛰️ SatQuery AI")
    st.caption("Vision-language assistant for satellite imagery")
    selected_page = st.radio(
        "Workspace",
        ["Analyze image", "Change detection", "Models", "History"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Inference runs on the Streamlit host; first use may download pretrained weights.")

if selected_page == "Analyze image":
    analyze_page()
elif selected_page == "Change detection":
    compare_page()
elif selected_page == "Models":
    model_status_page()
else:
    history_page()
