"""
Enhanced scoring engine for food products.
Includes nutrition scoring, additive detection, allergen detection, ultra-processed classification,
and environmental impact assessment using comprehensive ingredient database.
"""
import re
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from parsers import NutritionData
import ingredient_database

logger = logging.getLogger(__name__)


# Extended additive database
KNOWN_ADDITIVES = {
    # E-numbers and common additives
    "E250": {"risk": "high", "description": "Sodium nitrite, used in processed meats, linked to cancer risk."},
    "E251": {"risk": "high", "description": "Sodium nitrate, preservative linked to cancer risk."},
    "E621": {"risk": "medium", "description": "Monosodium glutamate (MSG), may cause headaches in sensitive individuals."},
    "E951": {"risk": "medium", "description": "Aspartame, artificial sweetener with potential health concerns."},
    "E952": {"risk": "medium", "description": "Saccharin, artificial sweetener."},
    "E211": {"risk": "medium", "description": "Sodium benzoate, preservative that may form benzene with vitamin C."},
    "BHA": {"risk": "medium", "description": "Butylated hydroxyanisole, preservative with potential endocrine effects."},
    "BHT": {"risk": "medium", "description": "Butylated hydroxytoluene, preservative similar to BHA."},
    "Red 40": {"risk": "medium", "description": "Artificial dye, potential hyperactivity in children."},
    "Yellow 5": {"risk": "medium", "description": "Tartrazine, artificial dye with potential allergic reactions."},
    "Yellow 6": {"risk": "medium", "description": "Sunset Yellow, artificial dye."},
    "Blue 1": {"risk": "low", "description": "Brilliant Blue, artificial dye."},
    "Blue 2": {"risk": "medium", "description": "Indigo Carmine, artificial dye."},
    "carrageenan": {"risk": "medium", "description": "Thickener that may cause digestive issues."},
    "polysorbate": {"risk": "low", "description": "Emulsifier, generally considered safe."},
    "sodium sulfite": {"risk": "medium", "description": "Preservative, may cause allergic reactions."},
    "sodium bisulfite": {"risk": "medium", "description": "Preservative, may cause allergic reactions."},
}

COMMON_ALLERGENS = [
    "milk", "dairy", "lactose",
    "egg", "eggs",
    "peanut", "peanuts",
    "tree nut", "tree nuts", "almond", "walnut", "cashew", "hazelnut", "pecan",
    "soy", "soya", "soybean",
    "wheat", "gluten", "barley", "rye",
    "fish", "shellfish", "shrimp", "crab", "lobster",
    "sesame", "sesame seed",
    "mustard",
]

# Ultra-processed indicators
ULTRA_PROCESSED_INDICATORS = [
    "emulsifier", "emulsifiers",
    "stabilizer", "stabilizers",
    "thickener", "thickeners",
    "artificial flavor", "artificial flavors",
    "artificial color", "artificial colors",
    "high fructose corn syrup", "hfcs",
    "hydrogenated", "partially hydrogenated",
    "modified starch", "modified starches",
    "dextrose", "maltodextrin",
    "sodium nitrite", "sodium nitrate",
    "carrageenan", "polysorbate",
    "monosodium glutamate", "msg",
]


def calculate_nutrition_score(nutrition: Dict) -> Dict[str, any]:
    """
    Calculate comprehensive nutrition score (Nutri-Score inspired).
    Returns score (0-100) and breakdown.
    """
    score = 100
    breakdown = {}
    
    # Negative points for unhealthy components
    sugars = nutrition.get("sugars", 0) or 0
    saturated_fat = nutrition.get("saturated_fat", 0) or 0
    sodium = nutrition.get("sodium", 0) or 0  # in mg
    calories = nutrition.get("calories", 0) or 0
    
    # Sugar penalty (0-20 points)
    sugar_penalty = min(sugars * 2, 20)
    score -= sugar_penalty
    breakdown["sugar_penalty"] = sugar_penalty
    
    # Saturated fat penalty (0-20 points)
    sat_fat_penalty = min(saturated_fat * 3, 20)
    score -= sat_fat_penalty
    breakdown["saturated_fat_penalty"] = sat_fat_penalty
    
    # Sodium penalty (0-20 points)
    # Convert mg to g for calculation, then scale
    sodium_g = sodium / 1000.0
    sodium_penalty = min(sodium_g * 0.5, 20)
    score -= sodium_penalty
    breakdown["sodium_penalty"] = sodium_penalty
    
    # Calorie penalty for very high calorie density (0-10 points)
    if calories > 400:
        calorie_penalty = min((calories - 400) / 20, 10)
        score -= calorie_penalty
        breakdown["calorie_penalty"] = calorie_penalty
    else:
        breakdown["calorie_penalty"] = 0
    
    # Positive points for healthy components
    fiber = nutrition.get("dietary_fiber", 0) or 0
    protein = nutrition.get("protein", 0) or 0
    
    # Fiber bonus (0-10 points)
    fiber_bonus = min(fiber * 2, 10)
    score += fiber_bonus
    breakdown["fiber_bonus"] = fiber_bonus
    
    # Protein bonus (0-10 points)
    protein_bonus = min(protein, 10)
    score += protein_bonus
    breakdown["protein_bonus"] = protein_bonus
    
    # Ensure score is between 0 and 100
    score = max(0, min(100, int(score)))
    
    # Determine grade
    if score >= 80:
        grade = "A"
    elif score >= 65:
        grade = "B"
    elif score >= 50:
        grade = "C"
    elif score >= 35:
        grade = "D"
    else:
        grade = "E"
    
    return {
        "score": score,
        "grade": grade,
        "breakdown": breakdown,
    }


def detect_additives(ingredients: List[str]) -> List[Dict]:
    """
    Detect and analyze additives in ingredient list.
    Returns list of flagged additives with risk levels.
    """
    flagged = []
    ingredients_lower = [ing.lower() for ing in ingredients]
    
    for ing in ingredients:
        ing_lower = ing.lower()
        
        # Check for E-numbers
        e_match = re.search(r'\be\d{3,4}\b', ing_lower)
        if e_match:
            e_code = e_match.group(0).upper()
            if e_code in KNOWN_ADDITIVES:
                flagged.append({
                    "ingredient": ing,
                    "additive_code": e_code,
                    "risk": KNOWN_ADDITIVES[e_code]["risk"],
                    "description": KNOWN_ADDITIVES[e_code]["description"],
                })
        
        # Check for named additives
        for additive_name, info in KNOWN_ADDITIVES.items():
            if additive_name.lower() in ing_lower and additive_name not in ["E250", "E251", "E621", "E951", "E952", "E211"]:
                # Avoid duplicate E-number matches
                flagged.append({
                    "ingredient": ing,
                    "additive_name": additive_name,
                    "risk": info["risk"],
                    "description": info["description"],
                })
                break
    
    # Deduplicate
    seen = set()
    unique_flagged = []
    for item in flagged:
        key = (item.get("ingredient", ""), item.get("additive_code", "") or item.get("additive_name", ""))
        if key not in seen:
            seen.add(key)
            unique_flagged.append(item)
    
    return unique_flagged


def detect_allergens(ingredients: List[str], ocr_text: Optional[str] = None) -> List[str]:
    """
    Detect common allergens in ingredients and OCR text.
    Uses fuzzy matching for better detection.
    """
    allergens_found = []
    text_to_search = " ".join(ingredients).lower()
    
    if ocr_text:
        text_to_search += " " + ocr_text.lower()
    
    for allergen in COMMON_ALLERGENS:
        # Direct match
        if allergen in text_to_search:
            allergens_found.append(allergen)
        # Check for "contains" or "may contain" statements
        elif re.search(rf"(?:contains|may contain|allergen).*?{re.escape(allergen)}", text_to_search, re.I):
            allergens_found.append(allergen)
    
    # Also check for explicit allergen statements
    allergen_statements = re.findall(
        r"(?:contains|may contain|allergen)[:\s]+([^\.\n]+)",
        text_to_search,
        re.I
    )
    for statement in allergen_statements:
        for allergen in COMMON_ALLERGENS:
            if allergen in statement.lower() and allergen not in allergens_found:
                allergens_found.append(allergen)
    
    return list(set(allergens_found))


def classify_ultra_processed(ingredients: List[str]) -> Dict[str, any]:
    """
    Classify if product is ultra-processed based on ingredient analysis.
    Returns classification and indicators found.
    """
    indicators_found = []
    ingredients_text = " ".join(ingredients).lower()
    
    for indicator in ULTRA_PROCESSED_INDICATORS:
        if indicator in ingredients_text:
            indicators_found.append(indicator)
    
    # Count indicators to determine level
    indicator_count = len(indicators_found)
    
    if indicator_count >= 5:
        level = "high"
        description = "Highly processed product with many artificial additives and processing aids."
    elif indicator_count >= 3:
        level = "medium"
        description = "Moderately processed product with several additives."
    elif indicator_count >= 1:
        level = "low"
        description = "Minimally processed product with some additives."
    else:
        level = "none"
        description = "Minimally or unprocessed product."
    
    return {
        "is_ultra_processed": indicator_count > 0,
        "level": level,
        "indicator_count": indicator_count,
        "indicators": indicators_found,
        "description": description,
    }


def calculate_confidence_score(
    ocr_quality: Dict,
    parsing_success: bool,
    nutrition_completeness: float,
    ai_confidence: Optional[float] = None,
) -> float:
    """
    Calculate overall confidence score for the analysis.
    Combines OCR quality, parsing success, and data completeness.
    """
    confidence = 0.5  # Base confidence
    
    # OCR quality contribution (0-0.3)
    if ocr_quality.get("passed", False):
        confidence += 0.2
    laplacian_var = ocr_quality.get("laplacian_variance", 0)
    if laplacian_var > 100:
        confidence += 0.1
    
    # Parsing success contribution (0-0.2)
    if parsing_success:
        confidence += 0.2
    
    # Nutrition completeness contribution (0-0.2)
    confidence += nutrition_completeness * 0.2
    
    # AI confidence contribution (0-0.1)
    if ai_confidence is not None:
        confidence += ai_confidence * 0.1
    
    return min(1.0, max(0.0, confidence))


def compute_comprehensive_score(
    ingredients: List[str],
    nutrition: Dict,
    ocr_text: Optional[str] = None,
    ocr_quality: Optional[Dict] = None,
    ai_confidence: Optional[float] = None,
    use_ingredient_db: bool = True,
) -> Dict[str, any]:
    """
    Compute comprehensive product score with all analyses including environmental impact.
    
    Args:
        ingredients: List of ingredient names
        nutrition: Nutrition data dictionary
        ocr_text: Optional OCR text for additional analysis
        ocr_quality: Optional OCR quality metrics
        ai_confidence: Optional AI confidence score
        use_ingredient_db: Whether to use comprehensive ingredient database
    
    Returns:
        Comprehensive scoring dictionary with health and environmental data
    """
    # Nutrition score (deterministic, based on extracted values)
    nutrition_score_data = calculate_nutrition_score(nutrition)
    
    # Comprehensive ingredient analysis using database
    ingredient_analysis = None
    if use_ingredient_db and ingredients:
        try:
            ingredient_analysis = ingredient_database.analyze_ingredients_comprehensive(
                ingredients, use_api=False  # Can enable API if configured
            )
        except Exception as e:
            logger.warning(f"Error in ingredient database analysis: {e}")
            ingredient_analysis = None
    
    # Enhanced additive analysis (combine database with regex)
    additives = detect_additives(ingredients)
    if ingredient_analysis:
        # Merge database findings with regex detection
        db_additives = ingredient_analysis.get("health", {}).get("additives", [])
        for db_add in db_additives:
            # Check if already in additives list
            if not any(a.get("ingredient", "").lower() == db_add.lower() for a in additives):
                # Find ingredient info from database
                ing_info = ingredient_database.lookup_ingredient_local(db_add)
                if ing_info:
                    additives.append({
                        "ingredient": db_add,
                        "additive_name": ing_info.name,
                        "risk": ing_info.health_risk,
                        "description": ing_info.description,
                        "source": "ingredient_database",
                    })
    
    # Enhanced allergen detection
    allergens = detect_allergens(ingredients, ocr_text)
    if ingredient_analysis:
        db_allergens = ingredient_analysis.get("health", {}).get("allergens", [])
        allergens = list(set(allergens + db_allergens))
    
    # Ultra-processed classification
    ultra_processed = classify_ultra_processed(ingredients)
    
    # Environmental impact scoring
    environmental_score = None
    if ingredient_analysis:
        try:
            environmental_score = ingredient_database.get_environmental_score(ingredient_analysis)
        except Exception as e:
            logger.warning(f"Error calculating environmental score: {e}")
    
    # Calculate nutrition completeness
    nutrition_fields = ["calories", "total_fat", "saturated_fat", "sodium", 
                      "total_carbohydrates", "dietary_fiber", "sugars", "protein"]
    filled_fields = sum(1 for field in nutrition_fields if nutrition.get(field) is not None)
    nutrition_completeness = filled_fields / len(nutrition_fields)
    
    # Overall confidence
    confidence = calculate_confidence_score(
        ocr_quality or {},
        len(ingredients) > 0,
        nutrition_completeness,
        ai_confidence,
    )
    
    # Enhanced risk assessment using ingredient database
    risk_factors = []
    if nutrition_score_data["score"] < 50:
        risk_factors.append("low_nutrition_score")
    if len(additives) > 3:
        risk_factors.append("many_additives")
    if any(a.get("risk") == "high" for a in additives):
        risk_factors.append("high_risk_additives")
    if ultra_processed["is_ultra_processed"] and ultra_processed["level"] in ["high", "medium"]:
        risk_factors.append("ultra_processed")
    
    # Add ingredient database risk factors
    if ingredient_analysis:
        health_summary = ingredient_analysis.get("health", {})
        if health_summary.get("overall_risk") == "high":
            risk_factors.append("high_health_risk_ingredients")
        if health_summary.get("overall_risk") == "medium":
            risk_factors.append("medium_health_risk_ingredients")
        
        env_summary = ingredient_analysis.get("environmental", {})
        if env_summary.get("overall_impact") == "high":
            risk_factors.append("high_environmental_impact")
    
    overall_risk = "low"
    if len(risk_factors) >= 3:
        overall_risk = "high"
    elif len(risk_factors) >= 1:
        overall_risk = "medium"
    
    # Calculate overall product score (weighted combination)
    overall_score = nutrition_score_data["score"]
    if environmental_score:
        # Weight: 70% nutrition, 30% environment
        overall_score = int(
            nutrition_score_data["score"] * 0.7 + environmental_score["score"] * 0.3
        )
    
    return {
        "nutrition_score": nutrition_score_data,
        "environmental_score": environmental_score,
        "overall_score": {
            "score": overall_score,
            "grade": (
                "A" if overall_score >= 80
                else "B" if overall_score >= 65
                else "C" if overall_score >= 50
                else "D" if overall_score >= 35
                else "F"
            ),
        },
        "additives": additives,
        "allergens": allergens,
        "ultra_processed": ultra_processed,
        "ingredient_analysis": ingredient_analysis.get("summary", {}) if ingredient_analysis else None,
        "confidence": confidence,
        "nutrition_completeness": nutrition_completeness,
        "risk_factors": risk_factors,
        "overall_risk": overall_risk,
        "data_sources": {
            "ingredient_database": use_ingredient_db and ingredient_analysis is not None,
            "nutrition_data": nutrition_completeness > 0,
        },
    }

