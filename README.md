---
title: SatQuery AI
emoji: 🛰️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# SatQuery AI — SIH26167

SatQuery AI is a local-first satellite/aerial image analysis application. It has a React dashboard, a FastAPI REST API, SQLite-backed analysis history, and optional pretrained inference adapters.

## Architecture

```text
React + Vite dashboard
        │ REST / multipart uploads
        ▼
FastAPI ─── SQLite metadata/history
   ├── Pillow / Rasterio image decoding and metadata
   ├── Ultralytics detector (COCO pretrained or custom weights)
   ├── Hugging Face SegFormer semantic segmentation
   ├── OpenCV pixel-difference change analysis
   └── ReportLab PDF reports
```

Inference is lazy-loaded. Results include model/algorithm status, and unavailable model results are returned as unavailable—not replaced with sample predictions. Pretrained general-scene weights are not a substitute for models validated on your region/sensor; configure and evaluate remote-sensing weights before operational use.

## Requirements

- Python 3.10+
- Node.js 18+
- Optional: a CUDA-enabled PyTorch install and compatible NVIDIA drivers for faster inference
- Internet access on first inference if pretrained weights must be downloaded

## Run locally

### Backend

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item backend\.env.example backend\.env
uvicorn app.main:app --app-dir backend --reload
```

The API is at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. Uploaded files and the SQLite database are stored under `backend/data/`.

If the dashboard reports that the API cannot be reached, start the backend in a separate terminal using the command above and confirm `http://localhost:8000/api/health` responds.

### Frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal. Set `VITE_API_URL` in `frontend/.env` if the API is hosted somewhere other than `http://localhost:8000`.

### Deploy as a Hugging Face Space

The root `Dockerfile` builds the React frontend and serves it from the FastAPI application, so the UI and API share one origin. Create a new Docker Space and push this repository to it, or connect the repository through Hugging Face. The Space listens on port `7860`; pretrained weights are fetched lazily on the first inference request.

### Deploy the Streamlit app

This repository includes `streamlit_app.py`, a Streamlit interface that calls the same Python inference modules as the FastAPI backend. To deploy on Streamlit Community Cloud, connect `piyushharinkhede/satquery-ai`, select branch `main`, set the app file to `streamlit_app.py`, and deploy. The app uses `requirements.txt`; initial setup and first model inference can take several minutes while dependencies and pretrained weights download. Streamlit Community Cloud local storage is temporary, so session history is not durable. The Streamlit app deploys independently from the React/FastAPI deployment.

The default CPU Space can run inference more slowly than a GPU. Its writable local filesystem is temporary: SQLite history, uploaded images, and cached model weights may be lost when the Space restarts. Configure persistent storage before relying on retained data. Avoid uploading sensitive imagery to a public demo.

## Model configuration and limitations

| Capability | Implementation | Configuration / notes |
|---|---|---|
| Object detection | Ultralytics YOLO inference | `DETECTION_MODEL_PATH` can point at compatible custom weights. Default `yolov8n.pt` is COCO-trained and may not recognize satellite-specific objects such as buildings or roads. |
| Segmentation and land-cover estimate | Hugging Face SegFormer semantic segmentation | `SEGMENTATION_MODEL_ID` defaults to `nvidia/segformer-b0-finetuned-ade-512-512`. Labels are mapped to broad categories when the model label names support it; this general-scene model is not validated for satellite imagery. |
| Change analysis | OpenCV aligned-size image differencing; optional SegFormer category-area comparison | Reports pixel change and overlay; optional category-area deltas are estimates, not proof of construction or land-use change. Images should be co-registered and radiometrically comparable. |
| Question answering | Evidence-grounded rules over returned detections, segmentation, and change metrics | No external LLM is used. Questions that cannot be answered from computed evidence receive an explicit limitation. |

Model weights are loaded on first use and cached by the model library. Weights are not bundled. If a dependency, configured model, or weight download is unavailable, the API reports the affected capability as unavailable.

For the complete model inventory, pretrained checkpoint provenance, and the project training record (including the datasets **not** used to train this project), see [MODEL_AND_DATASET_DOCUMENTATION.md](./MODEL_AND_DATASET_DOCUMENTATION.md).

### Dataset guidance

No dataset is bundled or used to train these pretrained models. For controlled evaluation or fine-tuning, review the official dataset terms and splits for xView or DOTA (aerial object detection), SpaceNet (building/road mapping), LoveDA (land-cover segmentation), and LEVIR-CD (building change detection). Confirm imagery resolution, geography, sensor, label definitions, and licenses match your intended use. Keep evaluation areas geographically disjoint from training data and report per-class metrics; do not treat these pretrained general-scene outputs as validated satellite predictions.

## API overview

- `GET /api/health` — service and model availability
- `POST /api/analyze` — upload JPG/PNG/TIFF and run selected analyses
- `POST /api/change-detection` — compare two uploaded images
- `POST /api/ask` — answer a question from a completed analysis
- `GET /api/history` — recent analyses
- `GET /api/analysis/{analysis_id}` — analysis detail
- `GET /api/report/{analysis_id}` — downloadable PDF report

See `/docs` for request schemas and the OpenAPI specification.

## Evaluation and tests

Run backend tests from the project root:

```powershell
python -m pytest
```

The tests cover upload validation, evidence-grounded question handling, and image-difference output. Model quality evaluation requires labeled data for the target geography/sensor. For detection, measure mAP; for semantic segmentation, mean IoU and per-class IoU; for change detection, precision/recall/F1 and IoU on co-registered pairs. Keep train/validation/test splits geographically disjoint to reduce leakage. No accuracy claim is made by this application.

## Security and operations

The local development API enables localhost CORS only. Configure `CORS_ORIGINS`, reverse-proxy limits, authentication, rate limiting, retention, and malware scanning before exposing it beyond a trusted network. Upload size is capped by `MAX_UPLOAD_MB`. Do not upload sensitive imagery to an untrusted deployment.
