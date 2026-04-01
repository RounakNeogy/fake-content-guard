from statistics import mean
from typing import Iterable

from .detectors import Signal


WEIGHTS = {
    "forensic-metadata": 0.2,
    "cnn-forensics": 0.35,
    "signal-processing": 0.15,
    "multimodal-llm": 0.3,
    "vit-forensics": 0.55,
}


def aggregate(signals: Iterable[Signal]) -> tuple[float, float, str, str, list[str]]:
    signals = list(signals)
    by_detector = {s.detector: s for s in signals}
    weighted_sum = 0.0
    weight_total = 0.0

    for s in signals:
        w = WEIGHTS.get(s.family, 0.2)
        weighted_sum += s.score * w
        weight_total += w

    final_score = weighted_sum / max(weight_total, 1e-9)

    # Cross-detector agreement boosts reduce false LOW verdicts for synthetic images.
    metadata_score = by_detector.get("metadata_analyzer").score if by_detector.get("metadata_analyzer") else 0.0
    frequency_score = (
        by_detector.get("frequency_artifact_detector").score
        if by_detector.get("frequency_artifact_detector")
        else 0.0
    )
    source_score = by_detector.get("source_pattern_detector").score if by_detector.get("source_pattern_detector") else 0.0
    hf_vit_score = by_detector.get("hf_vit_deepfake_detector").score if by_detector.get("hf_vit_deepfake_detector") else 0.0
    high_signal_count = len([s for s in signals if s.score >= 0.6])

    if metadata_score >= 0.55 and frequency_score >= 0.45:
        final_score += 0.16
    if source_score >= 0.55:
        final_score += 0.12
    if hf_vit_score >= 0.72:
        final_score += 0.18
    if high_signal_count >= 2:
        final_score += 0.1

    final_score = min(1.0, final_score)
    confidence = mean([s.confidence for s in signals]) if signals else 0.0

    if final_score >= 0.75:
        risk_level = "high"
        verdict = "Likely manipulated/synthetic"
    elif final_score >= 0.42:
        risk_level = "medium"
        verdict = "Suspicious: needs manual verification"
    else:
        risk_level = "low"
        verdict = "No strong manipulation indicators"

    recommendations = [
        "Cross-check with a trusted news/source archive before sharing.",
        "Run reverse image/video search for provenance verification.",
        "Treat this as probabilistic evidence, not final proof.",
    ]
    if risk_level != "low":
        recommendations.insert(0, "Avoid forwarding until independent verification is completed.")

    return final_score, confidence, risk_level, verdict, recommendations
