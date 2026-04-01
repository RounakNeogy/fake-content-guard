import io
import os
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlparse
from typing import Any, Optional

import numpy as np
from PIL import Image

HF_MODEL_ID = os.getenv("HF_DEEPFAKE_MODEL_ID", "buildborderless/CommunityForensics-DeepfakeDet-ViT")
HF_TOKEN = os.getenv("HUGGINGFACE_TOKEN")


@dataclass
class Signal:
    detector: str
    family: str
    score: float
    confidence: float
    rationale: str


class BaseDetector(ABC):
    name: str
    family: str

    @abstractmethod
    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        raise NotImplementedError


class HFViTDeepfakeDetector(BaseDetector):
    name = "hf_vit_deepfake_detector"
    family = "vit-forensics"
    _pipeline: Any = None
    _pipeline_error: Optional[str] = None
    _lock = threading.Lock()

    @classmethod
    def _load_pipeline(cls) -> None:
        if cls._pipeline is not None or cls._pipeline_error is not None:
            return

        with cls._lock:
            if cls._pipeline is not None or cls._pipeline_error is not None:
                return
            try:
                from transformers import pipeline
            except Exception as exc:
                cls._pipeline_error = f"transformers import failed: {exc}"
                return

            try:
                pipe_kwargs: dict[str, Any] = {}
                if HF_TOKEN:
                    pipe_kwargs["token"] = HF_TOKEN
                cls._pipeline = pipeline(
                    "image-classification",
                    model=HF_MODEL_ID,
                    **pipe_kwargs,
                )
            except Exception as exc:
                cls._pipeline_error = f"HF pipeline load failed: {exc}"

    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        self._load_pipeline()
        if self._pipeline is None:
            return Signal(
                self.name,
                self.family,
                0.5,
                0.2,
                f"Hugging Face ViT detector unavailable ({self._pipeline_error}).",
            )

        try:
            image = Image.open(io.BytesIO(media_bytes)).convert("RGB")
        except Exception:
            return Signal(self.name, self.family, 0.5, 0.25, "HF ViT detector supports image media only.")

        try:
            preds = self._pipeline(image)
            if not preds:
                return Signal(self.name, self.family, 0.5, 0.25, "HF ViT detector returned no prediction.")

            top = preds[0]
            label = str(top.get("label", "unknown")).lower()
            raw_score = float(top.get("score", 0.5))

            ai_label_tokens = ["ai", "fake", "synthetic", "deepfake", "generated"]
            is_ai_label = any(token in label for token in ai_label_tokens)
            risk_score = raw_score if is_ai_label else (1.0 - raw_score)
            risk_score = max(0.0, min(1.0, risk_score))

            confidence = max(0.4, min(0.95, 0.55 + abs(raw_score - 0.5)))
            rationale = (
                f"HF ViT model '{HF_MODEL_ID}' predicted '{top.get('label', 'unknown')}' "
                f"with score {raw_score:.3f}."
            )
            return Signal(self.name, self.family, risk_score, confidence, rationale)
        except Exception as exc:
            return Signal(self.name, self.family, 0.5, 0.2, f"HF ViT inference failed: {exc}")


class MetadataDetector(BaseDetector):
    name = "metadata_analyzer"
    family = "forensic-metadata"

    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        try:
            image = Image.open(io.BytesIO(media_bytes))
            exif = image.getexif()
            has_exif = bool(exif)
            software_tag = str(exif.get(305, "")).lower() if exif else ""

            suspicious_tokens = ["midjourney", "stable", "photoshop", "gimp", "comfyui", "adobe"]
            token_hit = any(token in software_tag for token in suspicious_tokens)

            if not has_exif:
                score = 0.58
                confidence = 0.62
                rationale = "No EXIF metadata found; many generated or re-exported assets lose metadata."
            else:
                score = 0.32
                confidence = 0.66
                rationale = "EXIF metadata present; lower manipulation risk from metadata perspective."

            if token_hit:
                score = min(1.0, score + 0.28)
                confidence = min(1.0, confidence + 0.1)
                rationale += " Editing/generation software signature was detected."

            return Signal(self.name, self.family, score, confidence, rationale)
        except Exception:
            return Signal(self.name, self.family, 0.5, 0.35, "Metadata inspection unavailable for this media type.")


class FrequencyDetector(BaseDetector):
    name = "frequency_artifact_detector"
    family = "cnn-forensics"

    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        try:
            image = Image.open(io.BytesIO(media_bytes)).convert("L").resize((256, 256))
            arr = np.array(image, dtype=np.float32)
            fft = np.fft.fftshift(np.fft.fft2(arr))
            magnitude = np.log(np.abs(fft) + 1e-6)

            center = magnitude[112:144, 112:144].mean()
            edges = np.concatenate(
                [
                    magnitude[:24, :].ravel(),
                    magnitude[-24:, :].ravel(),
                    magnitude[:, :24].ravel(),
                    magnitude[:, -24:].ravel(),
                ]
            ).mean()

            ratio = float(edges / (center + 1e-6))
            score = float(max(0.0, min(1.0, (ratio - 0.25) / 0.9)))
            confidence = float(max(0.4, min(0.9, 0.55 + abs(ratio - 0.5))))
            rationale = (
                "Detected non-natural high-frequency distribution typical of heavy synthesis/compression."
                if score > 0.6
                else "Frequency profile is within expected natural-image range."
            )
            return Signal(self.name, self.family, score, confidence, rationale)
        except Exception:
            return Signal(self.name, self.family, 0.5, 0.3, "Frequency detector could not process this file.")


class SemanticClaimDetector(BaseDetector):
    name = "semantic_claim_checker"
    family = "multimodal-llm"

    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        url_hint = media_url.lower()
        caption = (claimed_caption or "").lower()

        synthetic_tokens = ["ai generated", "deepfake", "synthetic", "parody", "satire", "render"]
        urgency_tokens = ["breaking", "urgent", "must share", "forward this", "exclusive leak"]
        inconsistent_tokens = ["100% real", "unedited", "raw footage"]

        token_score = 0.2
        if any(t in url_hint or t in caption for t in synthetic_tokens):
            token_score += 0.35
        if any(t in caption for t in urgency_tokens):
            token_score += 0.2
        if any(t in caption for t in inconsistent_tokens):
            token_score += 0.15

        token_score = min(1.0, token_score)
        confidence = 0.5 if claimed_caption else 0.35
        rationale = "Assessed source/caption language for deceptive framing patterns and synthetic markers."

        return Signal(self.name, self.family, token_score, confidence, rationale)


class SourcePatternDetector(BaseDetector):
    name = "source_pattern_detector"
    family = "multimodal-llm"

    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        parsed = urlparse(media_url.lower())
        host = parsed.netloc
        path = parsed.path

        ai_host_tokens = [
            "midjourney",
            "openart",
            "lexica",
            "stability",
            "civitai",
            "replicate",
            "huggingface",
            "playgroundai",
            "freepik",
        ]
        ai_path_tokens = [
            "generated",
            "synthetic",
            "ai-image",
            "deepfake",
            "txt2img",
            "img2img",
            "stable-diffusion",
        ]

        score = 0.12
        rationale_parts = ["Evaluated source URL patterns for synthetic-media indicators."]

        if any(token in host for token in ai_host_tokens):
            score += 0.5
            rationale_parts.append("Host includes known AI-content ecosystem indicators.")
        if any(token in path for token in ai_path_tokens):
            score += 0.25
            rationale_parts.append("Path includes generation-related terminology.")
        if "/cdn-cgi/" in path or "format=auto" in media_url.lower():
            score += 0.08

        score = min(1.0, score)
        confidence = 0.6 if score > 0.4 else 0.45
        rationale = " ".join(rationale_parts)
        return Signal(self.name, self.family, score, confidence, rationale)


class CompressionDetector(BaseDetector):
    name = "compression_anomaly_detector"
    family = "signal-processing"

    def detect(self, media_bytes: bytes, media_url: str, claimed_caption: Optional[str]) -> Signal:
        size_kb = len(media_bytes) / 1024.0
        ext = media_url.rsplit(".", 1)[-1].lower() if "." in media_url else ""

        unusual = 0.0
        if ext in {"jpg", "jpeg"} and size_kb < 40:
            unusual += 0.35
        if ext in {"png"} and size_kb > 6000:
            unusual += 0.2
        if "?" in media_url or "token=" in media_url.lower():
            unusual += 0.08

        score = min(1.0, 0.18 + unusual)
        confidence = 0.45
        rationale = "Estimated risk from file format and compression profile anomalies."
        return Signal(self.name, self.family, score, confidence, rationale)


def build_default_detectors() -> list[BaseDetector]:
    return [
        HFViTDeepfakeDetector(),
        MetadataDetector(),
        FrequencyDetector(),
        CompressionDetector(),
        SemanticClaimDetector(),
        SourcePatternDetector(),
    ]
