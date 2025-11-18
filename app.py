"""
FastAPI application for Food Scanner backend.
Implements complete data flow: OCR -> AI-Powered NER & Analysis -> Product Matching -> Response

Uses AI (OpenAI) for comprehensive Named Entity Recognition (NER) to extract:
- Ingredients, nutrition facts, product info, allergens
- Scoring (nutrition score, additives, ultra-processed classification)
- Health risk analysis

Falls back to regex-based parsing if AI is unavailable or disabled.
"""

import os
import tempfile
import logging
from fastapi import FastAPI, File, UploadFile, HTTPException, Form, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Optional
from pydantic import BaseModel
import google_ocr
import parsers
import product_matcher
import ai_analyzer
import scoring_engine

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Food Scanner API",
    description="Complete backend for food label scanning with OCR, AI analysis, and health scoring",
    version="1.0.0",
)


class ScanRequest(BaseModel):
    """Request model for scan endpoint (optional, for JSON body)."""

    user_id: Optional[str] = None
    barcode: Optional[str] = None
    locale: Optional[str] = "en"
    use_ai_enhancement: bool = True


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "message": "Food Scanner API is running",
        "status": "ok",
        "version": "1.0.0",
    }


@app.get("/health")
async def health():
    """Detailed health check."""
    return {
        "status": "healthy",
        "services": {
            "ocr": "ready",
            "ai": "ready" if os.getenv("OPENAI_API_KEY") else "not_configured",
            "product_matching": "ready",
        },
    }


@app.post("/scan")
async def scan_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user_id: Optional[str] = Form(None),
    barcode: Optional[str] = Form(None),
    locale: Optional[str] = Form("en"),
    use_ai_enhancement: bool = Form(True),
    require_ingredients_keyword: bool = Form(True),
    min_detected_words: int = Form(6),
    blur_threshold: float = Form(60.0),
    contrast_threshold: float = Form(12.0),
):
    """
    Main scan endpoint - complete food label analysis pipeline.

    Flow:
    1. Receive and validate image
    2. Preprocess image (CLAHE, quality checks)
    3. OCR with Google Vision
    4. Parse ingredients and nutrition data
    5. Product matching (if barcode provided)
    6. AI enhancement (optional)
    7. Comprehensive scoring
    8. Return structured results
    """
    # Validate file type
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="File must be an image. Supported formats: jpg, png, etc.",
        )

    temp_file_path = None
    try:
        # Save uploaded file temporarily
        suffix = os.path.splitext(file.filename)[1] if file.filename else ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name

        # Step 1: OCR
        try:
            ocr_result = google_ocr.perform_ocr_google(
                image_path=temp_file_path,
                require_ingredients_keyword=require_ingredients_keyword,
                min_detected_words=min_detected_words,
                blur_threshold=blur_threshold,
                contrast_threshold=contrast_threshold,
            )
        except google_ocr.OCRUnclearError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except Exception as e:
            logger.error(f"OCR error: {e}")
            raise HTTPException(
                status_code=500, detail=f"OCR processing error: {str(e)}"
            )

        ocr_text = ocr_result["ocr"]["full_text"]
        ocr_pages = ocr_result["ocr"]["pages"]
        quality_metrics = ocr_result["quality_metrics"]

        # Step 2: Fetch OpenFoodFacts data BEFORE AI processing (for citations and enrichment)
        # Try to get product data from OpenFoodFacts to enrich AI prompt with verified data
        off_product_data = None
        off_citations = {}
        
        # Try barcode lookup first
        if barcode:
            off_product_data = product_matcher.lookup_product_by_barcode(barcode)
            if off_product_data:
                off_citations = {"OpenFoodFacts": off_product_data.get("citation", {})}
                logger.info(f"Found OpenFoodFacts data for barcode: {barcode}")
        
        # If no barcode or barcode lookup failed, try to extract product name from OCR
        if not off_product_data and use_ai_enhancement:
            # Quick extraction of product name for search (before full AI analysis)
            try:
                # Simple regex to find potential product name (first few lines)
                lines = ocr_text.split('\n')[:5]
                potential_name = None
                for line in lines:
                    line = line.strip()
                    if line and len(line) > 3 and len(line) < 100:
                        # Skip common label text
                        if not any(skip in line.lower() for skip in ['nutrition', 'ingredient', 'serving', 'calories']):
                            potential_name = line
                            break
                
                if potential_name:
                    # Try search (rate limited, so use sparingly)
                    off_product_data = product_matcher.get_product_data_for_ai(
                        product_name=potential_name,
                        brand=None
                    )
                    if off_product_data:
                        off_citations = {"OpenFoodFacts": off_product_data.get("citation", {})}
                        logger.info(f"Found OpenFoodFacts data via search for: {potential_name}")
            except Exception as e:
                logger.warning(f"Error in OpenFoodFacts search: {e}")

        # Step 3: Comprehensive AI Analysis (NER + Extraction ONLY)
        # AI extracts data, scoring is done separately using deterministic algorithms
        # OpenFoodFacts data is included in prompt for better accuracy and citations
        if use_ai_enhancement:
            try:
                # Pass OpenFoodFacts data to AI for enrichment and citations
                ai_result = await ai_analyzer.comprehensive_ai_analysis(
                    ocr_text, quality_metrics, openfoodfacts_data=off_product_data
                )

                # Extract parsed data (AI only extracts, doesn't score)
                parsed = ai_result.get("parsed", {})
                ingredients = parsed.get("ingredients", [])
                nutrition_dict = parsed.get("nutrition", {})
                product_info = parsed.get("product_info", {})
                allergens = parsed.get("allergens", [])

                # Extract confidence metrics
                extraction_confidence = ai_result.get("extraction_confidence", {})
                ai_confidence = ai_result.get("overall_confidence", 0.0)
                ai_health_analysis = ai_result.get("ai_analysis", {})

                # Ensure nutrition dict has all expected fields (use None for missing)
                if not nutrition_dict:
                    nutrition_dict = {}
                else:
                    # Ensure all fields exist, use None for missing values
                    nutrition_fields = [
                        "calories",
                        "total_fat",
                        "saturated_fat",
                        "trans_fat",
                        "cholesterol",
                        "sodium",
                        "total_carbohydrates",
                        "dietary_fiber",
                        "sugars",
                        "protein",
                        "serving_size",
                        "servings_per_container",
                    ]
                    for field in nutrition_fields:
                        if field not in nutrition_dict:
                            nutrition_dict[field] = None

            except Exception as e:
                logger.warning(
                    f"AI analysis failed: {e}, falling back to basic parsing"
                )
                # Fallback to basic parsing if AI fails
                ingredients = parsers.extract_ingredients(ocr_text)
                nutrition_data = parsers.parse_nutrition_table(ocr_text)
                product_info = parsers.parse_product_info(ocr_text)

                nutrition_dict = {
                    "calories": nutrition_data.calories,
                    "total_fat": nutrition_data.total_fat,
                    "saturated_fat": nutrition_data.saturated_fat,
                    "trans_fat": nutrition_data.trans_fat,
                    "cholesterol": nutrition_data.cholesterol,
                    "sodium": nutrition_data.sodium,
                    "total_carbohydrates": nutrition_data.total_carbohydrates,
                    "dietary_fiber": nutrition_data.dietary_fiber,
                    "sugars": nutrition_data.sugars,
                    "protein": nutrition_data.protein,
                    "serving_size": nutrition_data.serving_size,
                    "servings_per_container": nutrition_data.servings_per_container,
                }

                # Set defaults for fallback
                ai_confidence = None
                ai_health_analysis = {}
                allergens = []
                extraction_confidence = {}
        else:
            # Use basic parsing when AI is disabled
            ingredients = parsers.extract_ingredients(ocr_text)
            nutrition_data = parsers.parse_nutrition_table(ocr_text)
            product_info = parsers.parse_product_info(ocr_text)

            nutrition_dict = {
                "calories": nutrition_data.calories,
                "total_fat": nutrition_data.total_fat,
                "saturated_fat": nutrition_data.saturated_fat,
                "trans_fat": nutrition_data.trans_fat,
                "cholesterol": nutrition_data.cholesterol,
                "sodium": nutrition_data.sodium,
                "total_carbohydrates": nutrition_data.total_carbohydrates,
                "dietary_fiber": nutrition_data.dietary_fiber,
                "sugars": nutrition_data.sugars,
                "protein": nutrition_data.protein,
                "serving_size": nutrition_data.serving_size,
                "servings_per_container": nutrition_data.servings_per_container,
            }

            # Set defaults
            ai_confidence = None
            ai_health_analysis = {}
            allergens = []
            extraction_confidence = {}

        # Step 4: Enrich with OpenFoodFacts data (if available and not already done)
        # Merge OpenFoodFacts data to enhance extracted data
        if off_product_data:
            enriched_data = product_matcher.enrich_ocr_data_with_product(
                {
                    "ingredients": ingredients,
                    "nutrition": nutrition_dict,
                    "product_info": product_info,
                },
                off_product_data,
            )
            # Prefer OCR-extracted data, but fill gaps with OpenFoodFacts
            if not ingredients:
                ingredients = enriched_data.get("ingredients", ingredients)
            # Fill missing nutrition values from OpenFoodFacts
            for key, value in enriched_data.get("nutrition", {}).items():
                if nutrition_dict.get(key) is None and value is not None:
                    nutrition_dict[key] = value
            # Update product info
            product_info.update(enriched_data.get("product_metadata", {}))
            # Merge citations
            off_citations.update(enriched_data.get("citations", {}))

        # Step 5: Compute deterministic scores based on extracted data
        # Scores are calculated using proven algorithms with ingredient database
        scores = scoring_engine.compute_comprehensive_score(
            ingredients=ingredients,
            nutrition=nutrition_dict,
            ocr_text=ocr_text,
            ocr_quality=quality_metrics,
            ai_confidence=ai_confidence,
            use_ingredient_db=True,  # Use comprehensive ingredient database
        )

        # Step 6: Build result payload
        result = {
            "success": True,
            "ocr": {
                "full_text": ocr_text,
                "pages": ocr_pages,
            },
            "parsed": {
                "ingredients": ingredients,
                "nutrition": nutrition_dict,
                "product_info": product_info,
                "allergens": allergens,
            },
            "scoring": {
                "nutrition_score": scores.get("nutrition_score", {}),
                "environmental_score": scores.get("environmental_score"),
                "overall_score": scores.get("overall_score", {}),
                "additives": scores.get("additives", []),
                "allergens": scores.get("allergens", allergens),
                "ultra_processed": scores.get("ultra_processed", {}),
                "overall_risk": scores.get("overall_risk", "medium"),
                "risk_factors": scores.get("risk_factors", []),
                "method": "deterministic",  # Indicate scores are algorithm-based, not AI-generated
                "ingredient_analysis": scores.get("ingredient_analysis"),
                "data_sources": scores.get("data_sources", {}),
            },
            "ai_analysis": ai_health_analysis if ai_health_analysis else None,
            "quality": {
                "ocr_quality": quality_metrics,
                "extraction_confidence": (
                    extraction_confidence if extraction_confidence else {}
                ),
                "overall_confidence": scores.get(
                    "confidence", ai_confidence if ai_confidence else 0.0
                ),
                "nutrition_completeness": scores.get("nutrition_completeness", 0.0),
                "data_quality": {
                    "ingredients_extracted": len(ingredients) > 0,
                    "nutrition_fields_filled": sum(
                        1 for v in nutrition_dict.values() if v is not None
                    ),
                    "total_nutrition_fields": len(nutrition_dict),
                },
            },
            "citations": off_citations if off_citations else None,
            "metadata": {
                "barcode": barcode,
                "barcode_matched": off_product_data is not None,
                "openfoodfacts_enriched": off_product_data is not None,
                "ai_enhanced": use_ai_enhancement and ai_confidence is not None,
                "model_used": (
                    "gpt-4o" if use_ai_enhancement and ai_confidence else None
                ),
                "locale": locale,
                "extraction_method": "ai_ner" if use_ai_enhancement else "regex",
                "data_sources": {
                    "ocr": True,
                    "openfoodfacts": off_product_data is not None,
                    "ingredient_database": True,
                },
            },
        }

        # Optional: Log telemetry (in background)
        if user_id:
            background_tasks.add_task(
                log_telemetry,
                user_id=user_id,
                result=result,
                barcode=barcode,
            )

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in scan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

    finally:
        # Clean up temporary file
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception:
                pass


def log_telemetry(user_id: str, result: dict, barcode: Optional[str] = None):
    """
    Log telemetry data for analytics and model improvement.
    In production, this would write to a database or analytics service.
    """
    try:
        # Log to file or database
        logger.info(
            f"Telemetry: user_id={user_id}, barcode={barcode}, "
            f"confidence={result.get('quality', {}).get('confidence', 0)}"
        )
        # In production: write to database, analytics service, etc.
    except Exception as e:
        logger.warning(f"Failed to log telemetry: {e}")


@app.post("/feedback")
async def submit_feedback(
    scan_id: str = Form(...),
    user_id: str = Form(...),
    correction: str = Form(...),
    field: str = Form(...),  # e.g., "ingredients", "nutrition"
):
    """
    Endpoint for user feedback/corrections to improve parsing accuracy.
    """
    try:
        # In production, store feedback in database for model retraining
        logger.info(
            f"Feedback received: scan_id={scan_id}, user_id={user_id}, "
            f"field={field}, correction={correction}"
        )

        return {
            "success": True,
            "message": "Feedback received. Thank you for helping improve our service!",
        }
    except Exception as e:
        logger.error(f"Error processing feedback: {e}")
        raise HTTPException(status_code=500, detail="Failed to process feedback")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
