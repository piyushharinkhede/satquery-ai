from typing import Any


def answer_question(question: str, result: dict[str, Any]) -> dict[str, Any]:
    normalized = question.lower().strip()
    summary = result.get("summary", {})
    detection = result.get("detection", {})
    segmentation = result.get("segmentation", {})
    has_change_context = any(
        term in normalized for term in ("change", "changed", "between", "before", "after")
    )
    if not has_change_context and any(
        term in normalized for term in ("object", "visible", "detect", "vehicle", "ship", "building")
    ):
        if not detection.get("available"):
            return unavailable("Object detection was unavailable for this analysis.")
        counts = detection.get("counts", {})
        if "building" in normalized:
            supported = {label.lower() for label in detection.get("supported_labels", [])}
            has_building_class = bool(supported.intersection({"building", "house", "skyscraper"}))
            if not has_building_class:
                distribution = segmentation.get("distribution", {})
                building_estimate = distribution.get("building")
                if segmentation.get("available") and building_estimate:
                    return evidence(
                        f"The detector has no dedicated building class. Segmentation estimates the mapped building class at {building_estimate['percentage']:.2f}% of image pixels; this is an area estimate, not a building count.",
                        "segmentation",
                        {"building": building_estimate},
                    )
                return unavailable(
                    "The configured detector has no dedicated building class, and segmentation evidence is unavailable."
                )
        if not counts:
            text = "The detector returned no objects above its model threshold."
        else:
            text = "Detected " + ", ".join(f"{count} {label}" for label, count in counts.items()) + "."
        return evidence(text, "object_detection", counts)
    if not has_change_context and any(
        term in normalized
        for term in ("vegetation", "water", "road", "barren", "land cover", "land-cover", "building area", "how much")
    ):
        if not segmentation.get("available"):
            return unavailable("Semantic segmentation was unavailable, so land-cover proportions cannot be reported.")
        distribution = segmentation.get("distribution", {})
        if not distribution:
            return evidence("The segmentation model produced no category distribution.", "segmentation", {})
        text = "; ".join(
            f"{category}: {values['percentage']:.2f}%"
            for category, values in distribution.items()
        )
        return evidence(f"Estimated land-cover distribution: {text}.", "segmentation", distribution)
    change = result.get("change")
    if any(term in normalized for term in ("change", "changed", "between", "before", "after")):
        if not change or not change.get("available"):
            return unavailable("This analysis does not contain a completed image comparison.")
        semantic = change.get("semantic_change", {})
        evidence_data = {
            "change_percentage": change["change_percentage"],
            "method": change["method"],
        }
        semantic_changes = semantic.get("category_changes", []) if semantic.get("available") else []
        if semantic_changes:
            evidence_data["land_cover_area_changes"] = semantic_changes
            details = "; ".join(
                f"{item['category']} {item['change_percentage_points']:+.2f} percentage points"
                for item in semantic_changes
            )
            text = (
                f"Pixel differencing marked {change['change_percentage']:.2f}% of compared pixels as changed. "
                f"Segmentation estimates these category-area changes: {details}. "
                "These estimates do not establish the cause."
            )
        else:
            text = (
                f"The pixel-difference method marked {change['change_percentage']:.2f}% of compared pixels as changed. "
                "This does not identify the semantic cause."
            )
        return evidence(
            text,
            "change_detection",
            evidence_data,
        )
    return unavailable(
        "I can answer questions about detected objects, estimated land-cover proportions, or pixel changes when those analyses are available."
    )


def evidence(text: str, source: str, data: Any) -> dict[str, Any]:
    return {"answer": text, "available": True, "evidence": {"source": source, "data": data}}


def unavailable(text: str) -> dict[str, Any]:
    return {"answer": text, "available": False, "evidence": None}
