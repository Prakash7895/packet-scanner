import re
import numpy as np
import cv2
from typing import Dict, Any
from google.cloud import vision
from dotenv import load_dotenv


load_dotenv()

# Make sure GOOGLE_APPLICATION_CREDENTIALS is set in env
client = vision.ImageAnnotatorClient()


class OCRUnclearError(Exception):
    """Raised when OCR confidence or image quality is insufficient."""

    pass


def _image_quality_checks_cv2(
    image_bgr: np.ndarray,
    blur_threshold: float = 60.0,
    contrast_threshold: float = 15.0,
) -> Dict[str, Any]:
    """
    Lightweight image-quality heuristics:
      - blur metric: variance of Laplacian (higher => sharper)
      - contrast metric: stddev of grayscale (higher => higher contrast)
    Returns metrics and 'passed' boolean.
    """
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    contrast = float(np.std(gray))
    h, w = gray.shape
    return {
        "laplacian_variance": float(lap_var),
        "contrast_std": contrast,
        "passed": (lap_var >= blur_threshold and contrast >= contrast_threshold),
        "h": int(h),
        "w": int(w),
    }


def preprocess_image_for_ocr_bytes(
    image_path: str, max_dim: int = 1600
) -> (bytes, np.ndarray):
    """
    Read image, resize if necessary, apply CLAHE contrast enhancement and mild denoise.
    Returns encoded JPEG bytes (for Vision) and the processed BGR image (for local checks).
    """
    img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Could not read image {image_path}")

    # Resize if large
    h, w = img.shape[:2]
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        img = cv2.resize(
            img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )

    # Convert to LAB and apply CLAHE on L channel for contrast enhancement
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    cl = clahe.apply(l)
    merged = cv2.merge((cl, a, b))
    final = cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    # Encode to JPEG bytes for Vision
    success, encoded = cv2.imencode(".jpg", final, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not success:
        raise RuntimeError("Failed to encode preprocessed image")
    return encoded.tobytes(), final


def call_google_vision_document_ocr(image_bytes: bytes) -> Dict[str, Any]:
    """Call Google Vision Document OCR and return structured `full_text` + page/blocks structure."""
    image = vision.Image(content=image_bytes)
    response = client.document_text_detection(image=image)
    if response.error.message:
        raise RuntimeError(f"Vision API error: {response.error.message}")

    full_text = (
        response.full_text_annotation.text if response.full_text_annotation else ""
    )
    pages = []
    for page in (
        response.full_text_annotation.pages if response.full_text_annotation else []
    ):
        page_blocks = []
        for block in page.blocks:
            block_lines = []
            for par in block.paragraphs:
                para_text = ""
                for word in par.words:
                    w = "".join([sym.text for sym in word.symbols])
                    para_text += w
                    # approximate space if detected by symbol property
                    if any(
                        (
                            hasattr(sym, "property")
                            and getattr(sym.property, "detected_break", None)
                            is not None
                        )
                        for sym in word.symbols
                    ):
                        para_text += " "
                if para_text:
                    block_lines.append(para_text)
            bbox = [
                (v.x if hasattr(v, "x") else 0, v.y if hasattr(v, "y") else 0)
                for v in block.bounding_box.vertices
            ]
            page_blocks.append({"text_lines": block_lines, "bbox": bbox})
        pages.append({"blocks": page_blocks})

    return {"full_text": full_text, "pages": pages}


def perform_ocr_google(
    image_path: str,
    require_ingredients_keyword: bool = True,
    min_detected_words: int = 6,
    blur_threshold: float = 60.0,
    contrast_threshold: float = 12.0,
) -> Dict[str, Any]:
    """
    Full OCR flow:
      - preprocess image (CLAHE etc)
      - run local quality checks (blur + contrast)
      - run Google Vision Document OCR
      - check that OCR detected enough words, and optionally that an 'ingredients' keyword is present
    If any check fails, raises OCRUnclearError with a user-friendly message.
    """
    image_bytes, processed_img = preprocess_image_for_ocr_bytes(image_path)
    metrics = _image_quality_checks_cv2(
        processed_img,
        blur_threshold=blur_threshold,
        contrast_threshold=contrast_threshold,
    )

    # Fail fast if local metrics indicate low quality
    if not metrics["passed"]:
        raise OCRUnclearError(
            f"Image quality insufficient for reliable OCR. Blur metric={metrics['laplacian_variance']:.1f}, "
            f"contrast={metrics['contrast_std']:.1f}. Please retake the photo in better light and ensure label is flat and in focus."
        )

    # Call Vision
    ocr_result = call_google_vision_document_ocr(image_bytes)
    full_text = ocr_result.get("full_text", "") or ""

    # Basic text-level checks
    words = re.findall(r"\w+", full_text)
    if len(words) < min_detected_words:
        raise OCRUnclearError(
            "OCR did not detect enough readable text. Please retake the photo closer to the label and ensure good lighting."
        )

    # Optional: require ingredients keyword (approximate)
    if require_ingredients_keyword:
        if not re.search(r"ingredients?\b", full_text, flags=re.I):
            # fallback checks for 'contains' or other variants
            if not re.search(
                r"contains\b|may contain\b|ingredient[s]*\b", full_text, flags=re.I
            ):
                raise OCRUnclearError(
                    "Could not locate the ingredient list on the label. Please take a clear photo of the ingredient list (usually on the back of the package)."
                )

    # Success: return structured data
    return {"ocr": ocr_result, "quality_metrics": metrics}


# Example usage
if __name__ == "__main__":
    img_path = "./test-images/test2.png"
    out = perform_ocr_google(img_path)
    print("---- Full text: ----")
    print(out["ocr"]["full_text"])
