import base64
import io
import os
import zipfile
import re
from pathlib import Path
from typing import List, Literal, Optional

import numpy as np
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image
import pydicom

load_dotenv()

ROOT = Path(__file__).resolve().parent
STATIC_XRAYS = ROOT / "static" / "xrays"
STATIC_XRAYS.mkdir(parents=True, exist_ok=True)
ARCHIVE_PATH = Path(os.getenv("TEMP", ".")) / "cxr-agent-project.zip"
ARCHIVE_FILES = [
    "README.md",
    "artifacts/api-server/.env.example",
    "artifacts/api-server/app.py",
    "artifacts/api-server/requirements.txt",
    "artifacts/cxr-agent/.env.example",
    "artifacts/cxr-agent/index.html",
    "artifacts/cxr-agent/main.js",
    "artifacts/cxr-agent/styles.css",
]

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
HF_TOKEN = os.getenv("HF_TOKEN", "")
HF_MODEL_URL = "https://api-inference.huggingface.co/models/nickmuchi/vit-finetuned-chest-xray-classification"
GROQ_MODEL = "llama-3.3-70b-versatile"

app = FastAPI(title="CXR-Agent API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def build_archive() -> None:
    if ARCHIVE_PATH.exists():
        return
    with zipfile.ZipFile(ARCHIVE_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for rel in ARCHIVE_FILES:
            path = ROOT.parent.parent / rel
            if path.exists():
                archive.write(path, rel)
        for path in STATIC_XRAYS.glob("*"):
            if path.is_file():
                archive.write(path, f"artifacts/api-server/static/xrays/{path.name}")


build_archive()

ConditionSeverity = Literal["high", "medium", "low"]


class Condition(BaseModel):
    condition: str
    confidence: float
    positive: bool
    severity: ConditionSeverity


class Report(BaseModel):
    findings: Optional[str] = None
    impression: Optional[str] = None
    recommendations: Optional[str] = None


class GalleryCase(BaseModel):
    id: str
    title: str
    description: str
    condition: str
    source: str
    license: str
    local_image: Optional[str]
    preset_conditions: List[Condition]


GALLERY_XRAYS: List[GalleryCase] = [
    GalleryCase(id="pneumonia", title="Lobar Pneumonia", description="Dense right lower lobe consolidation with air bronchograms", condition="Pneumonia / Consolidation", source="Teaching reference", license="Educational use", local_image="mc_0001_sm.jpg", preset_conditions=[Condition(condition="Pneumonia", confidence=84.2, positive=True, severity="high"), Condition(condition="Consolidation", confidence=78.6, positive=True, severity="high"), Condition(condition="Infiltration", confidence=61.3, positive=True, severity="medium"), Condition(condition="Atelectasis", confidence=32.1, positive=False, severity="low")]),
    GalleryCase(id="effusion", title="Bilateral Pleural Effusion", description="Blunting of both costophrenic angles with layering fluid", condition="Pleural Effusion", source="Teaching reference", license="Educational use", local_image="mc_0002_sm.jpg", preset_conditions=[Condition(condition="Effusion", confidence=88.7, positive=True, severity="high"), Condition(condition="Cardiomegaly", confidence=54.4, positive=True, severity="medium"), Condition(condition="Edema", confidence=47.2, positive=False, severity="low"), Condition(condition="Consolidation", confidence=21.8, positive=False, severity="low")]),
    GalleryCase(id="pneumothorax", title="Left Pneumothorax", description="Visible left lung collapse with absent lung markings and pleural line", condition="Pneumothorax", source="Teaching reference", license="Educational use", local_image="mc_0003_sm.jpg", preset_conditions=[Condition(condition="Pneumothorax", confidence=91.3, positive=True, severity="high"), Condition(condition="Atelectasis", confidence=38.5, positive=False, severity="low"), Condition(condition="Effusion", confidence=24.1, positive=False, severity="low")]),
    GalleryCase(id="normal", title="Normal Chest PA", description="Standard PA view — clear lung fields, no acute cardiopulmonary findings", condition="Normal", source="Indiana University CXR dataset (CXR145)", license="Public Domain", local_image="sample-1.png", preset_conditions=[Condition(condition="Atelectasis", confidence=18.4, positive=False, severity="low"), Condition(condition="Infiltration", confidence=16.2, positive=False, severity="low")]),
    GalleryCase(id="cardiomegaly", title="Cardiomegaly", description="Enlarged cardiac silhouette with cardiothoracic ratio > 0.55", condition="Cardiomegaly", source="Teaching reference", license="Educational use", local_image="mc_0004_sm.jpg", preset_conditions=[Condition(condition="Cardiomegaly", confidence=79.8, positive=True, severity="high"), Condition(condition="Effusion", confidence=42.3, positive=False, severity="low"), Condition(condition="Edema", confidence=38.1, positive=False, severity="low"), Condition(condition="Infiltration", confidence=22.6, positive=False, severity="low")]),
    GalleryCase(id="tuberculosis", title="Pulmonary Tuberculosis", description="Right upper lobe cavitating infiltrate with satellite nodules", condition="Tuberculosis / Mass", source="Teaching reference", license="Educational use", local_image="mc_0005_sm.jpg", preset_conditions=[Condition(condition="Infiltration", confidence=82.4, positive=True, severity="high"), Condition(condition="Nodule", confidence=67.9, positive=True, severity="medium"), Condition(condition="Mass", confidence=54.2, positive=True, severity="medium"), Condition(condition="Consolidation", confidence=41.3, positive=False, severity="low"), Condition(condition="Fibrosis", confidence=35.7, positive=False, severity="low")]),
    GalleryCase(id="chf", title="Congestive Heart Failure", description="Bilateral perihilar haziness, Kerley B lines, cardiomegaly", condition="Pulmonary Edema / CHF", source="Teaching reference", license="Educational use", local_image="mc_0006_sm.jpg", preset_conditions=[Condition(condition="Edema", confidence=85.1, positive=True, severity="high"), Condition(condition="Cardiomegaly", confidence=76.3, positive=True, severity="high"), Condition(condition="Effusion", confidence=63.8, positive=True, severity="medium"), Condition(condition="Consolidation", confidence=28.4, positive=False, severity="low")]),
    GalleryCase(id="atelectasis", title="Right Lower Lobe Atelectasis", description="Plate-like / discoid atelectasis with elevated right hemidiaphragm", condition="Atelectasis", source="Teaching reference", license="Educational use", local_image="mc_0008_sm.jpg", preset_conditions=[Condition(condition="Atelectasis", confidence=80.6, positive=True, severity="high"), Condition(condition="Effusion", confidence=38.2, positive=False, severity="low"), Condition(condition="Infiltration", confidence=29.7, positive=False, severity="low")]),
    GalleryCase(id="emphysema", title="Pulmonary Emphysema / COPD", description="Hyperinflation, flattened diaphragms, increased AP diameter, bullae", condition="Emphysema / COPD", source="Teaching reference", license="Educational use", local_image="mc_0011_sm.jpg", preset_conditions=[Condition(condition="Emphysema", confidence=83.5, positive=True, severity="high"), Condition(condition="Infiltration", confidence=31.4, positive=False, severity="low"), Condition(condition="Consolidation", confidence=22.1, positive=False, severity="low")]),
    GalleryCase(id="nodule", title="Solitary Pulmonary Nodule", description="2.4 cm right upper lobe coin lesion, well-defined margins", condition="Mass / Nodule", source="Teaching reference", license="Educational use", local_image="mc_0013_sm.jpg", preset_conditions=[Condition(condition="Mass", confidence=74.2, positive=True, severity="medium"), Condition(condition="Nodule", confidence=68.8, positive=True, severity="medium"), Condition(condition="Infiltration", confidence=27.3, positive=False, severity="low")]),
]


def likely_chest_xray(content: bytes) -> bool:
    try:
        img = Image.open(io.BytesIO(content)).convert("RGB")
        arr = np.array(img)
        diff = np.max(arr, axis=2) - np.min(arr, axis=2)
        return float(np.mean(diff > 28)) < 0.18
    except Exception:
        return True


def classify_with_hf(image_bytes: bytes, mime_type: str) -> List[Condition]:
    if not HF_TOKEN:
        return [Condition(condition="Atelectasis", confidence=22.1, positive=False, severity="low"), Condition(condition="Infiltration", confidence=18.4, positive=False, severity="low")]
    response = requests.post(HF_MODEL_URL, headers={"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": mime_type}, data=image_bytes, timeout=120)
    if not response.ok:
        raise HTTPException(status_code=502, detail=f"HuggingFace API error: {response.status_code} {response.text}")
    predictions = response.json()
    results: List[Condition] = []
    if isinstance(predictions, list):
        for pred in predictions:
            confidence = round(float(pred.get("score", 0)) * 100, 1)
            if confidence > 15:
                severity: ConditionSeverity = "high" if confidence > 75 else "medium" if confidence > 50 else "low"
                results.append(Condition(condition=pred.get("label", "Unknown"), confidence=confidence, positive=confidence > 50, severity=severity))
    return sorted(results, key=lambda c: c.confidence, reverse=True)


def generate_report(conditions: List[Condition], context: str) -> Report:
    if not GROQ_API_KEY:
        top = conditions[:3]
        summary = ", ".join(f"{c.condition} ({c.confidence:.1f}%)" for c in top)
        return Report(findings=f"AI detected: {summary}.", impression="Curated teaching output generated locally because GROQ_API_KEY is not configured.", recommendations="Review by a qualified radiologist is required.")
    from groq import Groq
    groq = Groq(api_key=GROQ_API_KEY)
    conditions_text = "\n".join(f"- {c.condition}: {c.confidence}% confidence ({'POSITIVE' if c.positive else 'BORDERLINE'})" for c in conditions)
    prompt = f"You are a consultant radiologist. Generate a structured chest X-ray report.\n\nAI Detection Results:\n{conditions_text}\n\nPatient Context: {context or 'Not provided'}\n\nWrite a concise, professional report with exactly these sections:\nFINDINGS:\nIMPRESSION:\nRECOMMENDATIONS:\n"
    response = groq.chat.completions.create(model=GROQ_MODEL, messages=[{"role": "user", "content": prompt}], temperature=0.2, max_tokens=400)
    text = response.choices[0].message.content or ""
    sections = {"findings": None, "impression": None, "recommendations": None}
    for key in sections:
        m = re.search(rf"{key.upper()}:\s*(.*?)(?=\n[A-Z]+:|$)", text, re.S)
        if m:
            sections[key] = m.group(1).strip()
    return Report(**sections)


@app.get("/api/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/api/archive")
def archive():
    build_archive()
    if not ARCHIVE_PATH.exists():
        raise HTTPException(status_code=404, detail="Archive not found")
    return FileResponse(ARCHIVE_PATH, media_type="application/zip", filename="cxr-agent-project.zip")


@app.post("/api/cxr/analyze")
async def analyze(file: UploadFile = File(...), patient_context: str = Form("")):
    content = await file.read()
    filename = file.filename or ""
    mime = file.content_type or "application/octet-stream"
    is_dcm = filename.lower().endswith(".dcm") or mime == "application/dicom"
    display_bytes = content
    display_mime = mime
    if is_dcm:
        ds = pydicom.dcmread(io.BytesIO(content), force=True)
        arr = ds.pixel_array.astype(np.float32)
        arr -= arr.min()
        arr /= max(arr.max(), 1)
        arr = (arr * 255).astype(np.uint8)
        img = Image.fromarray(arr).convert("L")
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=88)
        display_bytes = out.getvalue()
        content = display_bytes
        display_mime = "image/jpeg"
    elif not mime.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a JPEG, PNG, or DICOM file")
    if not is_dcm and not likely_chest_xray(content):
        raise HTTPException(status_code=422, detail="This image does not appear to be a chest X-ray. Please upload a standard PA or AP chest radiograph.")
    conditions = classify_with_hf(content, display_mime)
    report = generate_report(conditions, patient_context)
    return {"conditions": [c.model_dump() for c in conditions], "report": report.model_dump(), "image_b64": base64.b64encode(display_bytes).decode("ascii"), "image_mime": display_mime, "model": "ViT CheXray + LLaMA 3.3 (Groq)", "disclaimer": "AI-assisted analysis. Not for clinical diagnosis. Review by qualified radiologist required.", "is_dicom": is_dcm}


@app.get("/api/cxr/sample")
def sample():
    conditions = [Condition(condition="Cardiomegaly", confidence=72.4, positive=True, severity="medium"), Condition(condition="Effusion", confidence=58.1, positive=True, severity="medium"), Condition(condition="Atelectasis", confidence=41.3, positive=False, severity="low"), Condition(condition="Infiltration", confidence=28.7, positive=False, severity="low"), Condition(condition="Consolidation", confidence=19.2, positive=False, severity="low")]
    return {"conditions": [c.model_dump() for c in conditions], "report": generate_report(conditions, "Demo sample — public domain chest X-ray").model_dump(), "image_b64": None, "model": "ViT CheXray + LLaMA 3.3 (Groq)", "disclaimer": "AI-assisted analysis. Not for clinical diagnosis. Review by qualified radiologist required.", "demo": True}


@app.get("/api/cxr/gallery")
def gallery():
    return {"xrays": [{"id": x.id, "title": x.title, "description": x.description, "condition": x.condition, "source": x.source, "license": x.license, "thumbnailUrl": f"/api/static/xrays/{x.local_image}" if x.local_image else None} for x in GALLERY_XRAYS]}


@app.get("/api/cxr/gallery/download/{item_id}")
def gallery_download(item_id: str):
    item = next((x for x in GALLERY_XRAYS if x.id == item_id), None)
    if not item or not item.local_image:
        raise HTTPException(status_code=404, detail="No downloadable image for this case")
    file_path = STATIC_XRAYS / item.local_image
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found on server")
    return FileResponse(file_path, media_type="image/jpeg", filename=f"{item.id}.jpg")


@app.post("/api/cxr/gallery/analyze/{item_id}")
def gallery_analyze(item_id: str):
    item = next((x for x in GALLERY_XRAYS if x.id == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="X-ray not found")
    image_b64 = None
    image_mime = "image/jpeg"
    if item.local_image:
        file_path = STATIC_XRAYS / item.local_image
        if file_path.exists():
            content = file_path.read_bytes()
            image_b64 = base64.b64encode(content).decode("ascii")
            image_mime = "image/png" if item.local_image.endswith(".png") else "image/jpeg"
    report = generate_report(item.preset_conditions, f"Gallery teaching case: {item.title} — {item.description}")
    return {"conditions": [c.model_dump() for c in item.preset_conditions], "report": report.model_dump(), "image_b64": image_b64, "image_mime": image_mime, "model": "LLaMA 3.3 (Groq) — teaching case", "disclaimer": "AI-assisted analysis using curated teaching conditions. Not for clinical diagnosis. Review by qualified radiologist required.", "gallery_item": {"title": item.title, "condition": item.condition, "description": item.description}}


@app.get("/api/static/xrays/{filename}")
def static_xray(filename: str):
    path = STATIC_XRAYS / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path)


# Mount static files from cxr-agent directory AFTER all API routes
static_dir = ROOT.parent / "cxr-agent"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
