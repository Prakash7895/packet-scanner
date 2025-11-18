"""
Parsing module for extracting ingredients and nutrition data from OCR text.
"""
import re
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass


@dataclass
class NutritionData:
    """Structured nutrition data."""
    calories: Optional[float] = None
    total_fat: Optional[float] = None
    saturated_fat: Optional[float] = None
    trans_fat: Optional[float] = None
    cholesterol: Optional[float] = None
    sodium: Optional[float] = None
    total_carbohydrates: Optional[float] = None
    dietary_fiber: Optional[float] = None
    sugars: Optional[float] = None
    protein: Optional[float] = None
    serving_size: Optional[str] = None
    servings_per_container: Optional[float] = None


def normalize_unit(value: float, unit: str) -> Tuple[float, str]:
    """
    Normalize units to standard format.
    Returns (value, normalized_unit).
    """
    unit_lower = unit.lower().strip()
    
    # Convert mg to g
    if unit_lower in ['mg', 'milligrams']:
        return value / 1000.0, 'g'
    
    # Convert mcg to mg
    if unit_lower in ['mcg', 'micrograms', 'μg']:
        return value / 1000.0, 'mg'
    
    # Standard units
    if unit_lower in ['g', 'grams', 'gram']:
        return value, 'g'
    if unit_lower in ['kg', 'kilograms']:
        return value * 1000, 'g'
    
    return value, unit


def extract_ingredients(ocr_text: str) -> List[str]:
    """
    Parse raw OCR text to extract a list of ingredients.
    Uses multiple strategies to find ingredient lists.
    """
    text = ocr_text.lower()
    ingredients = []
    
    # Strategy 1: Look for "Ingredients:" or "INGREDIENTS"
    patterns = [
        r"ingredients?[:\s]+(.*?)(?:\n\n|\n\s*\n|nutrition|allergen|contains|$)",
        r"ingredients?\s*list[:\s]+(.*?)(?:\n\n|\n\s*\n|nutrition|allergen|contains|$)",
        r"contains[:\s]+(.*?)(?:\n\n|\n\s*\n|nutrition|allergen|$)",
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            raw = match.group(1).strip()
            # Clean up the text
            raw = re.sub(r'\s+', ' ', raw)
            # Split by common delimiters
            items = re.split(r'[,;]', raw)
            for item in items:
                item = item.strip()
                # Remove common prefixes/suffixes
                item = re.sub(r'^[\d\.\-\s]+', '', item)  # Remove leading numbers
                item = re.sub(r'\([^)]*\)', '', item)  # Remove parenthetical notes
                item = item.strip('.,;: ')
                if item and len(item) > 2:
                    ingredients.append(item)
            if ingredients:
                break
    
    # Strategy 2: If no ingredients found, try to find text after common markers
    if not ingredients:
        # Look for text blocks that might be ingredients
        lines = ocr_text.split('\n')
        in_ingredients_section = False
        for line in lines:
            if re.search(r'ingredients?', line, re.I):
                in_ingredients_section = True
                continue
            if in_ingredients_section:
                if re.search(r'nutrition|allergen|calories', line, re.I):
                    break
                # Extract potential ingredients from line
                items = re.split(r'[,;]', line)
                for item in items:
                    item = item.strip()
                    if item and len(item) > 2:
                        ingredients.append(item)
    
    # Clean and deduplicate
    cleaned = []
    seen = set()
    for ing in ingredients:
        ing_clean = ing.lower().strip()
        if ing_clean and ing_clean not in seen:
            seen.add(ing_clean)
            cleaned.append(ing)
    
    return cleaned


def parse_nutrition_table(ocr_text: str) -> NutritionData:
    """
    Parse nutrition facts table from OCR text.
    Extracts key nutritional values with unit normalization.
    """
    nutrition = NutritionData()
    text = ocr_text.lower()
    
    # Common patterns for nutrition facts
    patterns = {
        'calories': [
            r'calories[:\s]+(\d+(?:\.\d+)?)\s*(?:kcal|cal)?',
            r'energy[:\s]+(\d+(?:\.\d+)?)\s*(?:kcal|cal)?',
        ],
        'total_fat': [
            r'total\s+fat[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
            r'fat[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
        'saturated_fat': [
            r'saturated\s+fat[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
            r'sat\.?\s+fat[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
        'trans_fat': [
            r'trans\s+fat[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
        'cholesterol': [
            r'cholesterol[:\s]+(\d+(?:\.\d+)?)\s*(mg|g)',
        ],
        'sodium': [
            r'sodium[:\s]+(\d+(?:\.\d+)?)\s*(mg|g)',
        ],
        'total_carbohydrates': [
            r'total\s+carbohydrate[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
            r'carbohydrate[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
            r'carbs?[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
        'dietary_fiber': [
            r'dietary\s+fiber[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
            r'fiber[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
        'sugars': [
            r'sugars?[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
            r'total\s+sugars?[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
        'protein': [
            r'protein[:\s]+(\d+(?:\.\d+)?)\s*(g|mg)',
        ],
    }
    
    # Extract values
    for field, field_patterns in patterns.items():
        for pattern in field_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = float(match.group(1))
                unit = match.group(2) if len(match.groups()) > 1 else 'g'
                normalized_value, normalized_unit = normalize_unit(value, unit)
                setattr(nutrition, field, normalized_value)
                break
    
    # Extract serving size
    serving_patterns = [
        r'serving\s+size[:\s]+([^\n]+)',
        r'serving[:\s]+([^\n]+?)(?:\n|calories|$)',
    ]
    for pattern in serving_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            nutrition.serving_size = match.group(1).strip()
            break
    
    # Extract servings per container
    servings_patterns = [
        r'servings?\s+per\s+container[:\s]+(\d+(?:\.\d+)?)',
        r'servings?\s+per\s+package[:\s]+(\d+(?:\.\d+)?)',
    ]
    for pattern in servings_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            nutrition.servings_per_container = float(match.group(1))
            break
    
    return nutrition


def locate_ingredient_block(ocr_pages: List[Dict]) -> Optional[str]:
    """
    Locate ingredient block using bounding box proximity and keyword search.
    Returns the text block most likely to contain ingredients.
    """
    ingredient_keywords = ['ingredient', 'contains', 'may contain']
    
    best_block = None
    best_score = 0
    
    for page in ocr_pages:
        for block in page.get('blocks', []):
            text_lines = block.get('text_lines', [])
            block_text = ' '.join(text_lines).lower()
            
            # Score based on keyword presence
            score = 0
            for keyword in ingredient_keywords:
                if keyword in block_text:
                    score += 10
            
            # Prefer blocks with more text (likely ingredient lists)
            score += len(text_lines) * 0.5
            
            if score > best_score:
                best_score = score
                best_block = ' '.join(text_lines)
    
    return best_block


def parse_product_info(ocr_text: str) -> Dict[str, Any]:
    """
    Parse product information (brand, product name, etc.) from OCR text.
    """
    info = {}
    lines = ocr_text.split('\n')
    
    # Try to extract brand/product name from first few lines
    for i, line in enumerate(lines[:5]):
        line = line.strip()
        if line and len(line) > 2:
            # Skip common header text
            if not re.search(r'nutrition|ingredient|calories|serving', line, re.I):
                if 'brand' not in info:
                    info['brand'] = line
                elif 'product_name' not in info:
                    info['product_name'] = line
                    break
    
    return info

