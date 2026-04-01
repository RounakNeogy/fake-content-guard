# Fake Content Guard

Fake Content Guard is a browser-first assistant that helps users detect potentially fake, manipulated, or AI-generated images/videos before sharing them.

It combines multiple detector families in a single backend and exposes results in a simple Chrome/Edge extension workflow.

## Why this application

Misinformation spreads fastest through media that looks real. A single detector is often brittle, so this project uses an ensemble approach:

1. Multiple independent signals (forensics, metadata, source patterns, semantics, model inference)
2. Combined probabilistic risk score with confidence
3. Clear user-facing verdicts (`LOW`, `MEDIUM`, `HIGH`) and recommendations

This makes the system more practical and robust for real-world use than one-model-only pipelines.

## What this project contains

1. Backend API (`FastAPI`) for media analysis
2. Browser extension (`Manifest V3`) for usability and quick testing
3. Supporting docs for evaluation and rollout

## Folder structure

```text
fake-content-guard/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── detectors.py          # Individual detectors (including HF ViT deepfake model)
│   │   ├── ensemble.py           # Weighted aggregation and risk labeling
│   │   ├── main.py               # FastAPI routes
│   │   └── schemas.py            # Request/response schemas
│   ├── .env.example              # Optional environment variables
│   ├── README.md                 # Backend-specific notes
│   └── requirements.txt
├── extension/
│   ├── manifest.json
│   ├── popup.html
│   ├── popup.css
│   ├── popup.js                  # Popup actions (scan page / pick specific media)
│   ├── content.js                # In-page media collection, pick mode, badges
│   ├── background.js             # Calls backend API and returns analysis
│   └── README.md
├── docs/
│   ├── evaluation-mapping.md
│   └── implementation-plan.md
└── README.md
```

## Detection approach

Current ensemble includes:

1. `hf_vit_deepfake_detector`
2. `metadata_analyzer`
3. `frequency_artifact_detector`
4. `compression_anomaly_detector`
5. `semantic_claim_checker`
6. `source_pattern_detector`

Each detector outputs a score and rationale. `ensemble.py` combines them with weights and agreement boosts to produce final risk.

## How to start

### 1) Start backend API

```bash
cd /Users/rounakneogy/Desktop/hackathon/fake-content-guard/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

```bash
export HUGGINGFACE_TOKEN=your_free_hf_token
export HF_DEEPFAKE_MODEL_ID=buildborderless/CommunityForensics-DeepfakeDet-ViT
```

Run the API:

```bash
uvicorn app.main:app --reload --port 8080
```

Check:

1. Health: `http://localhost:8080/health`
2. Swagger docs: `http://localhost:8080/docs`

### 2) Load browser extension

1. Open `chrome://extensions`
2. Turn on `Developer mode`
3. Click `Load unpacked`
4. Select `/Users/rounakneogy/Desktop/hackathon/fake-content-guard/extension`
5. Pin `Fake Content Guard` from extensions menu

### 3) Use the app

Option A: Scan top media from current page
1. Open a media-heavy webpage
2. Open extension popup
3. Click `Scan Current Page`

Option B: Analyze one specific media item
1. Open extension popup
2. Click `Pick Specific Image/Video`
3. Click the exact image/video in the page
4. View result in popup and on-page badge/toast

## Notes

1. First run can be slower because the HF model may download.
2. If HF model fails to load, the backend still works with other detectors.
