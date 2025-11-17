# google_ocr.py
import io
import os
from typing import Dict, List, Any, Tuple

import cv2
import numpy as np
from PIL import Image
from google.cloud import vision
from google.cloud.vision_v1 import types
from dotenv import load_dotenv


load_dotenv()

# NOTE: make sure GOOGLE_APPLICATION_CREDENTIALS env var is set to your service account JSON

client = vision.ImageAnnotatorClient()


def preprocess_image_for_ocr(image_path: str, max_dim: int = 1600) -> bytes:
    """
    Preprocess image to improve OCR accuracy:
    - resize preserving aspect ratio (cap largest side)
    - convert to grayscale
    - denoise via bilateral filter
    - apply adaptive threshold (helps small text on complex backgrounds)
    - return JPG bytes
    """
    img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Could not read image {image_path}")

    # Resize
    h, w = img.shape[:2]
    scale = 1.0
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        img = cv2.resize(
            img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )

    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Denoise while preserving edges
    denoised = cv2.bilateralFilter(gray, d=9, sigmaColor=75, sigmaSpace=75)

    # Adaptive threshold to emphasize text
    th = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 15
    )

    # Optional morphological (close gaps)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 1))
    morph = cv2.morphologyEx(th, cv2.MORPH_CLOSE, kernel)

    # Convert back to color and JPG bytes (Vision works fine with color/jpg)
    final = cv2.cvtColor(morph, cv2.COLOR_GRAY2BGR)

    # Use imencode and return bytes (handles unicode paths)
    success, encoded_image = cv2.imencode(
        ".jpg", final, [int(cv2.IMWRITE_JPEG_QUALITY), 90]
    )
    if not success:
        raise RuntimeError("Failed to encode preprocessed image")
    return encoded_image.tobytes()


def call_google_vision_document_ocr(image_bytes: bytes) -> Dict[str, Any]:
    """
    Calls Vision Document/Text detection to return structured response:
    - full_text: linear text
    - pages -> blocks -> paragraphs -> words with bounding boxes (useful for layout/table parsing)
    """
    image = vision.Image(content=image_bytes)

    # Use full_document_text_detection for best layout/table extraction
    response = client.document_text_detection(image=image)
    if response.error.message:
        raise RuntimeError(f"Vision API error: {response.error.message}")

    # Full raw text
    full_text = response.full_text_annotation.text

    # Also return the page/block/paragraph/word structure for layout parsing
    pages = []
    for page in response.full_text_annotation.pages:
        page_blocks = []
        for block in page.blocks:
            block_text = []
            for par in block.paragraphs:
                para_text = ""
                for word in par.words:
                    w = "".join([sym.text for sym in word.symbols])
                    para_text += w
                    # include spaces when needed (Vision doesn't preserve spaces explicitly)
                    if any(
                        sym.property.detected_break.type_ != 0 for sym in word.symbols
                    ):
                        para_text += " "
                block_text.append(para_text)
            # bounding box for the block (4 vertices)
            bbox = [(v.x, v.y) for v in block.bounding_box.vertices]
            page_blocks.append({"text_lines": block_text, "bbox": bbox})
        pages.append({"blocks": page_blocks})
    return {"full_text": full_text, "pages": pages}


def perform_ocr_google(image_path: str) -> Dict[str, Any]:
    """
    Full OCR pipeline:
    - preprocess locally to improve OCR
    - call Google Cloud Vision Document OCR
    - return structured output
    """
    image_bytes = preprocess_image_for_ocr(image_path)
    result = call_google_vision_document_ocr(image_bytes)
    return result


# Example usage
if __name__ == "__main__":
    img_path = "./test5.png"
    out = perform_ocr_google(img_path)
    print("---- Full text: ----")
    print(out["full_text"])
    print("---- Pages/blocks structured data count: ----")
    print(len(out["pages"]), out)
