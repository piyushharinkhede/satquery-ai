import numpy as np

from backend.app.imaging import ImageValidationError, validate_image_bytes
from backend.app.models import analyze_change
from backend.app.qa import answer_question


def test_upload_validation_rejects_mismatched_format():
    try:
        validate_image_bytes("satellite.exe", b"not an image")
    except ImageValidationError as exc:
        assert "Supported formats" in str(exc)
    else:
        raise AssertionError("Unsupported extension must be rejected")


def test_change_analysis_is_zero_for_identical_images():
    image = np.zeros((32, 32, 3), dtype=np.uint8)
    result = analyze_change(image, image.copy())
    assert result["available"] is True
    assert result["change_percentage"] == 0
    assert result["changed_pixels"] == 0


def test_question_answers_do_not_invent_unavailable_predictions():
    result = answer_question(
        "How much vegetation is present?",
        {"segmentation": {"available": False}, "detection": {"available": False}},
    )
    assert result["available"] is False
    assert "unavailable" in result["answer"]


def test_change_question_uses_semantic_change_evidence():
    result = answer_question(
        "Did vegetation change between the images?",
        {
            "change": {
                "available": True,
                "change_percentage": 12.5,
                "method": "OpenCV absolute grayscale pixel difference",
                "semantic_change": {
                    "available": True,
                    "category_changes": [
                        {
                            "category": "vegetation",
                            "change_percentage_points": -4.25,
                        }
                    ],
                },
            }
        },
    )
    assert result["available"] is True
    assert "vegetation -4.25 percentage points" in result["answer"]


def test_building_question_does_not_claim_negative_for_unsupported_detector_class():
    result = answer_question(
        "Are there any buildings?",
        {
            "detection": {
                "available": True,
                "counts": {},
                "supported_labels": ["person", "car", "boat"],
            },
            "segmentation": {"available": False},
        },
    )
    assert result["available"] is False
    assert "no dedicated building class" in result["answer"]
