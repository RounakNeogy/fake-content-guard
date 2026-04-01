import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .detectors import build_default_detectors
from .ensemble import aggregate
from .schemas import AnalyzeResponse, AnalyzeUrlRequest, DetectorSignal

app = FastAPI(title="Fake Content Guard API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DETECTORS = build_default_detectors()


@app.get("/health")
def health() -> dict:
    return {"ok": True, "detectors": [d.name for d in DETECTORS]}


@app.post("/analyze-url", response_model=AnalyzeResponse)
async def analyze_url(payload: AnalyzeUrlRequest) -> AnalyzeResponse:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(payload.media_url)
            response.raise_for_status()
            media_bytes = response.content
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to fetch media URL: {exc}")

    signals = [d.detect(media_bytes, payload.media_url, payload.claimed_caption) for d in DETECTORS]
    final_score, confidence, risk_level, verdict, recommendations = aggregate(signals)

    return AnalyzeResponse(
        final_score=final_score,
        risk_level=risk_level,
        confidence=confidence,
        verdict=verdict,
        recommendations=recommendations,
        signals=[
            DetectorSignal(
                detector=s.detector,
                family=s.family,
                score=s.score,
                confidence=s.confidence,
                rationale=s.rationale,
            )
            for s in signals
        ],
    )


@app.post("/analyze-upload", response_model=AnalyzeResponse)
async def analyze_upload(file: UploadFile = File(...)) -> AnalyzeResponse:
    media_bytes = await file.read()
    if not media_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    signals = [d.detect(media_bytes, file.filename or "uploaded_asset", None) for d in DETECTORS]
    final_score, confidence, risk_level, verdict, recommendations = aggregate(signals)

    return AnalyzeResponse(
        final_score=final_score,
        risk_level=risk_level,
        confidence=confidence,
        verdict=verdict,
        recommendations=recommendations,
        signals=[
            DetectorSignal(
                detector=s.detector,
                family=s.family,
                score=s.score,
                confidence=s.confidence,
                rationale=s.rationale,
            )
            for s in signals
        ],
    )
