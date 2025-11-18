# Food Scanner API Documentation

## Overview

Complete backend implementation for food label scanning with OCR, AI analysis, and health scoring.

## Data Flow

1. **User uploads image** → POST `/scan`
2. **Image preprocessing** → CLAHE enhancement, quality checks
3. **OCR** → Google Vision Document OCR
4. **Parsing** → Extract ingredients and nutrition data
5. **Product matching** → OpenFoodFacts barcode lookup (optional)
6. **AI Enhancement** → OpenAI-powered parsing and analysis (optional)
7. **Scoring** → Comprehensive health scoring
8. **Response** → Structured JSON with all results

## Endpoints

### POST `/scan`

Main endpoint for scanning food labels.

**Request:**
- `file`: Image file (multipart/form-data)
- `user_id`: Optional user identifier
- `barcode`: Optional barcode for product matching
- `locale`: Language locale (default: "en")
- `use_ai_enhancement`: Enable AI enhancement (default: true)
- `require_ingredients_keyword`: Require "ingredients" keyword (default: true)
- `min_detected_words`: Minimum words for OCR (default: 6)
- `blur_threshold`: Image blur threshold (default: 60.0)
- `contrast_threshold`: Image contrast threshold (default: 12.0)

**Response:**
```json
{
  "success": true,
  "ocr": {
    "full_text": "...",
    "pages": [...]
  },
  "parsed": {
    "ingredients": [...],
    "nutrition": {
      "calories": 100,
      "total_fat": 5.0,
      ...
    },
    "product_info": {...}
  },
  "scoring": {
    "nutrition_score": {
      "score": 75,
      "grade": "B",
      "breakdown": {...}
    },
    "additives": [...],
    "allergens": [...],
    "ultra_processed": {...},
    "overall_risk": "medium"
  },
  "ai_analysis": {...},
  "quality": {
    "ocr_quality": {...},
    "confidence": 0.85,
    "nutrition_completeness": 0.9
  },
  "metadata": {...}
}
```

### POST `/feedback`

Submit user feedback for model improvement.

**Request:**
- `scan_id`: Scan identifier
- `user_id`: User identifier
- `correction`: Corrected data
- `field`: Field name (e.g., "ingredients", "nutrition")

### GET `/health`

Health check endpoint with service status.

## Environment Variables

- `GOOGLE_APPLICATION_CREDENTIALS`: Path to Google Cloud service account JSON
- `OPENAI_API_KEY`: OpenAI API key for AI enhancement (optional)

## Installation

```bash
pip install -r requirements.txt
```

## Running

```bash
python app.py
```

Or with uvicorn:
```bash
uvicorn app:app --reload
```

## Modules

- **`google_ocr.py`**: Google Vision OCR integration
- **`parsers.py`**: Ingredients and nutrition parsing
- **`product_matcher.py`**: OpenFoodFacts barcode lookup
- **`ai_analyzer.py`**: OpenAI-powered analysis
- **`scoring_engine.py`**: Comprehensive health scoring

