# ai_backend_scoring.py

import re
import json
import numpy as np
from typing import List, Dict
from PIL import Image
import pytesseract
import easyocr

# Mock data sources (can later be replaced by real APIs/databases)
KNOWN_ADDITIVES = {
    "E250": {
        "risk": "high",
        "description": "Sodium nitrite, used in processed meats, linked to cancer risk.",
    },
    "BHA": {
        "risk": "medium",
        "description": "Butylated hydroxyanisole, preservative with potential endocrine effects.",
    },
    "Red 40": {
        "risk": "medium",
        "description": "Artificial dye, potential hyperactivity in children.",
    },
}

COMMON_ALLERGENS = [
    "milk",
    "egg",
    "peanut",
    "tree nut",
    "soy",
    "wheat",
    "fish",
    "shellfish",
    "gluten",
    "sesame",
]


def extract_ingredients(text: str) -> List[str]:
    """Parse raw OCR text to extract a list of ingredients."""
    text = text.lower()
    match = re.search(r"ingredients?:\s*(.+)", text)
    if not match:
        return []
    raw = match.group(1)
    raw = raw.split(".")[0]  # stop at first period
    items = re.split(r",|;|\(|\)", raw)
    return [i.strip() for i in items if i.strip()]


def analyze_additives(ingredients: List[str]) -> List[Dict]:
    """Check ingredients against known additive risks."""
    results = []
    for ing in ingredients:
        key = ing.upper()
        if key in KNOWN_ADDITIVES:
            results.append(
                {
                    "ingredient": ing,
                    "risk": KNOWN_ADDITIVES[key]["risk"],
                    "description": KNOWN_ADDITIVES[key]["description"],
                }
            )
    return results


def detect_allergens(ingredients: List[str]) -> List[str]:
    """Highlight presence of common allergens."""
    allergens = []
    for ing in ingredients:
        for allergen in COMMON_ALLERGENS:
            if allergen in ing:
                allergens.append(allergen)
    return list(set(allergens))


def nutritional_score(nutrition_data: Dict[str, float]) -> int:
    """Compute a simple health score based on nutritional values."""
    score = 100
    score -= min(nutrition_data.get("sugars", 0) * 2, 20)
    score -= min(nutrition_data.get("saturated_fat", 0) * 2, 20)
    score -= min(nutrition_data.get("sodium", 0) / 100, 20)
    score += min(nutrition_data.get("fiber", 0) * 2, 10)
    score += min(nutrition_data.get("protein", 0), 10)
    return max(0, min(100, int(score)))


def rate_product(ocr_text: str, nutrition_data: Dict[str, float]) -> Dict:
    ingredients = extract_ingredients(ocr_text)
    additives = analyze_additives(ingredients)
    allergens = detect_allergens(ingredients)
    health_score = nutritional_score(nutrition_data)

    return {
        "health_score": health_score,
        "ingredients": ingredients,
        "additives": additives,
        "allergens": allergens,
    }


def perform_ocr_easyocr(image_path: str) -> str:
    reader = easyocr.Reader(["en"])
    result = reader.readtext(image_path, detail=0)
    return " ".join(result)


def perform_ocr(image_path: str) -> str:
    """Extract text from image using Tesseract OCR."""
    image = Image.open(image_path)
    text = pytesseract.image_to_string(image)
    return text


# Example usage (mocked):
if __name__ == "__main__":
    image_path = "./test5.png"  # Replace with your image file
    ocr_text = perform_ocr(image_path)
    print("OCR Text Extracted:\n", ocr_text)

    ocr2 = perform_ocr_easyocr(image_path)
    print("OCR2", ocr2)

    # mock_nutrition = {
    #     "sugars": 12.0,
    #     "saturated_fat": 1.5,
    #     "sodium": 350,
    #     "fiber": 1.0,
    #     "protein": 2.0,
    # }
    # result = rate_product(ocr_text, mock_nutrition)
    # print("\nHealth Analysis:\n", json.dumps(result, indent=2))
