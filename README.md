# CXR-Agent (Python Setup)

CXR-Agent is a chest X-ray analysis app with a Python FastAPI backend and a static frontend. It uses a Vision Transformer (ViT) model for X-ray classification and Groq's LLaMA 3.3 for generating radiology reports.

## Features
- **X-ray Upload**: Support for JPEG, PNG, and DICOM (.dcm) files
- **AI Classification**: ViT model screens for pulmonary & cardiac pathologies
- **DICOM Conversion**: Automatically converts DICOM files to JPEG for analysis
- **Report Generation**: LLaMA 3.3 via Groq synthesizes structured radiology reports
- **Sample Gallery**: 10 teaching cases with curated conditions
- **Web UI**: Interactive interface for uploading and analyzing X-rays

## Prerequisites
- Python 3.8+
- pip (Python package manager)

## Installation & Setup

### 1. Clone/Navigate to Project
```bash
cd c:\Users\User\Downloads\cxr-agent-project-python
```

### 2. Create Virtual Environment
```bash
# Create venv
python -m venv venv

# Activate venv (Windows)
venv\Scripts\activate

# Or on macOS/Linux:
# source venv/bin/activate
```

### 3. Install Dependencies
```bash
cd artifacts/api-server
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy the example env files and fill in your API keys:

```bash
# Copy env files
copy .env.example .env
```

Edit `artifacts/api-server/.env` and add:
```
GROQ_API_KEY=your_groq_api_key_here
HF_TOKEN=your_huggingface_token_here
```

**How to get API keys:**
- **Groq API Key**: Sign up at https://console.groq.com and create an API key
- **HuggingFace Token**: Create account at https://huggingface.co and generate a token in settings

### 5. Run the Server

From `artifacts/api-server` directory (with venv activated):
```bash
uvicorn app:app --reload --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
```

### 6. Access the Application

Open your browser and go to:
- **Web UI**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **API Health Check**: http://localhost:8000/api/healthz

## Usage

### Upload & Analyze X-ray
1. Go to http://localhost:8000
2. Click "Drop chest X-ray here" or select a file (JPEG, PNG, DICOM)
3. (Optional) Add patient context in the text area
4. Click "Analyse X-ray"
5. View detected findings and AI-generated radiology report

### Try Demo
Click the "Demo" button to see a sample analysis without uploading a file.

### Use Sample Gallery
1. Click "Sample X-Ray Gallery" to expand
2. Browse 10 teaching cases with different conditions
3. Click "Analyse" on any case to generate a report

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/healthz` | Health check |
| POST | `/api/cxr/analyze` | Upload & analyze X-ray |
| GET | `/api/cxr/sample` | Get sample analysis |
| GET | `/api/cxr/gallery` | List gallery cases |
| POST | `/api/cxr/gallery/analyze/{id}` | Analyze gallery case |
| GET | `/api/cxr/gallery/download/{id}` | Download gallery image |
| GET | `/api/static/xrays/{filename}` | Get X-ray image |

## Project Structure

```
artifacts/
├── api-server/          # FastAPI backend
│   ├── app.py          # Main application
│   ├── requirements.txt # Python dependencies
│   ├── .env.example    # Environment template
│   └── static/xrays/   # Sample X-ray images
└── cxr-agent/          # Frontend (static files)
    ├── index.html      # Main page
    ├── main.js         # Application logic
    └── styles.css      # Styling
```

## Backend Technologies

- **FastAPI**: Modern Python web framework
- **Uvicorn**: ASGI server
- **Pillow**: Image processing
- **PyDICOM**: DICOM file handling
- **NumPy**: Array operations
- **Requests**: HTTP library
- **Groq**: LLaMA model API
- **HuggingFace**: ViT classification model

## Troubleshooting

### Module import errors
- Ensure venv is activated
- Run `pip install -r requirements.txt` again

### API key issues
- Check `.env` file has correct keys
- Restart server after updating `.env`

### DICOM conversion fails
- Ensure PyDICOM is installed: `pip install pydicom`

### Images not showing in gallery
- Verify files exist in `static/xrays/`
- Check file permissions

## Notes

- **Educational Use Only**: This project is for learning and research purposes
- **Not FDA-Cleared**: Do not use for clinical decision-making
- **Review Required**: All AI outputs must be reviewed by qualified radiologists
- **Disclaimer**: See the warning on the application UI

## Environment Variables Reference

`artifacts/api-server/.env`:
```
GROQ_API_KEY=sk_xxxxxxxxxxxxxxxxxxxx
HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxx
```

Leave blank to disable specific features (falls back to demo data).
