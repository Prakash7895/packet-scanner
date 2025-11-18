# Food Scanner API

A FastAPI backend for food label scanning with OCR, AI analysis, and health scoring.

## Prerequisites

- Python 3.8+
- Google Cloud Vision API credentials
- (Optional) OpenAI API key for AI enhancement

## Setup

### 1. Activate Virtual Environment

```bash
source my_Env/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Set up the required environment variables:

**Required:**
```bash
export GOOGLE_APPLICATION_CREDENTIALS="$(pwd)/google-service-accounts.json"
```

**Optional (for AI enhancement):**
```bash
export OPENAI_API_KEY="your-openai-api-key-here"
```

**Optional (for OpenFoodFacts API identification):**
```bash
export APP_NAME="FoodScanner"
export APP_VERSION="1.0.0"
export CONTACT_EMAIL="your-email@example.com"
```

You can also create a `.env` file in the project root:
```
GOOGLE_APPLICATION_CREDENTIALS=./google-service-accounts.json
OPENAI_API_KEY=your-openai-api-key-here
APP_NAME=FoodScanner
APP_VERSION=1.0.0
CONTACT_EMAIL=your-email@example.com
```

**Note:** The app automatically uses [Open Food Facts API](https://openfoodfacts.github.io/openfoodfacts-server/api/) to enrich product data with verified information and citations. No API key required for OpenFoodFacts (it's free and open).

The app uses `python-dotenv` to automatically load `.env` files.

## Running the Application

### Option 1: Run directly with Python

```bash
python app.py
```

### Option 2: Run with uvicorn (recommended for development)

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- **API**: http://localhost:8000
- **Health Check**: http://localhost:8000/health
- **API Docs**: http://localhost:8000/docs (FastAPI auto-generated Swagger UI)
- **Alternative Docs**: http://localhost:8000/redoc

## Testing the API

### Using curl:

```bash
curl -X POST "http://localhost:8000/scan" \
  -F "file=@test-images/test1.png" \
  -F "use_ai_enhancement=true"
```

### Using the interactive docs:

Visit http://localhost:8000/docs to use the interactive Swagger UI where you can test endpoints directly.

## Debugging

### Using Cursor/VS Code Debugger

The project includes debugger configurations in `.vscode/launch.json`. To debug:

1. **Set breakpoints** in your code by clicking in the gutter next to line numbers
2. **Open the Run and Debug panel** (Cmd+Shift+D on Mac, Ctrl+Shift+D on Windows/Linux)
3. **Select a debug configuration**:
   - **Python: FastAPI (Uvicorn)** - Runs with uvicorn, auto-reload enabled
   - **Python: Current File (app.py)** - Runs app.py directly
   - **Python: FastAPI (Debug Mode)** - Runs with debug logging enabled
4. **Press F5** or click the green play button to start debugging

The debugger will:
- Stop at breakpoints
- Allow you to inspect variables
- Step through code line by line
- View call stacks

### Using Python Debugger (pdb)

You can also add breakpoints directly in code:

```python
import pdb; pdb.set_trace()  # Add this line where you want to break
```

Or use `breakpoint()` (Python 3.7+):
```python
breakpoint()  # Add this line where you want to break
```

### Debugging Tips

- Set breakpoints in `app.py` endpoints to debug request handling
- Debug OCR processing in `google_ocr.py`
- Debug parsing logic in `parsers.py`
- Debug AI analysis in `ai_analyzer.py`
- Use the debug console to evaluate expressions while paused

## Features

- **OCR Processing**: Google Vision API for accurate text extraction
- **AI-Powered Extraction**: GPT-4o for Named Entity Recognition (NER)
- **OpenFoodFacts Integration**: Automatic product data enrichment with citations
- **Comprehensive Scoring**: Nutrition, environmental, and health risk scoring
- **Ingredient Database**: Health and environmental impact data for ingredients
- **Data Validation**: All extracted data validated for accuracy
- **Citations**: Source attribution for better user reliability

## Project Structure

- `app.py` - FastAPI application and endpoints
- `google_ocr.py` - Google Vision OCR integration
- `parsers.py` - Ingredients and nutrition parsing
- `product_matcher.py` - OpenFoodFacts API integration with citations
- `ai_analyzer.py` - OpenAI-powered analysis with OpenFoodFacts enrichment
- `scoring_engine.py` - Comprehensive health and environmental scoring
- `ingredient_database.py` - Ingredient health and environmental database
- `test-images/` - Sample test images

## Data Sources & Citations

The app uses multiple data sources and provides citations:

- **Open Food Facts**: Product data, nutrition, ingredients, Nutri-Score, Eco-Score
  - License: Open Database License (ODbL)
  - API: https://world.openfoodfacts.org/api/v2/
  - Citation included in response

- **Ingredient Database**: Health and environmental impact data
  - Sources: WHO, FDA, USDA, IARC, EFSA, AHA, FAO, WWF

- **OCR**: Google Cloud Vision API

- **AI Analysis**: OpenAI GPT-4o

For detailed API documentation, see [API_DOCUMENTATION.md](API_DOCUMENTATION.md).
