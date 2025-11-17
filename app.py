import os
import tempfile
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from typing import Optional
import google_ocr

app = FastAPI(title="Food Scanner API", description="OCR API for scanning food labels")


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"message": "Food Scanner API is running", "status": "ok"}


@app.post("/scan")
async def scan_image(
    file: UploadFile = File(...),
    require_ingredients_keyword: bool = True,
    min_detected_words: int = 6,
    blur_threshold: float = 60.0,
    contrast_threshold: float = 12.0,
):
    """
    Scan an uploaded image file and extract text using Google Vision OCR.

    Parameters:
    - file: Image file to scan (supports common image formats: jpg, png, etc.)
    - require_ingredients_keyword: Whether to require 'ingredients' keyword in the text
    - min_detected_words: Minimum number of words required for successful OCR
    - blur_threshold: Minimum blur metric threshold
    - contrast_threshold: Minimum contrast threshold

    Returns:
    - OCR results including full text, structured pages, and quality metrics
    """
    # Validate file type
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="File must be an image. Supported formats: jpg, png, etc.",
        )

    # Create temporary file to save uploaded image
    temp_file = None
    try:
        # Create a temporary file with appropriate extension
        suffix = os.path.splitext(file.filename)[1] if file.filename else ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            # Save uploaded file content
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name

        # Perform OCR
        try:
            result = google_ocr.perform_ocr_google(
                image_path=temp_file_path,
                require_ingredients_keyword=require_ingredients_keyword,
                min_detected_words=min_detected_words,
                blur_threshold=blur_threshold,
                contrast_threshold=contrast_threshold,
            )

            return JSONResponse(
                content={
                    "success": True,
                    "full_text": result["ocr"]["full_text"],
                    "pages": result["ocr"]["pages"],
                    "quality_metrics": result["quality_metrics"],
                }
            )

        except google_ocr.OCRUnclearError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except Exception as e:
            raise HTTPException(
                status_code=500, detail=f"OCR processing error: {str(e)}"
            )

    finally:
        # Clean up temporary file
        if temp_file and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception:
                pass  # Ignore cleanup errors


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
