"""
Comprehensive ingredient database with health and environmental impact data.
Supports local database and third-party API integration.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# Third-party API endpoints (can be configured via environment variables)
INGREDIENT_API_URL = os.getenv("INGREDIENT_API_URL", None)
INGREDIENT_API_KEY = os.getenv("INGREDIENT_API_KEY", None)


@dataclass
class IngredientInfo:
    """Structured ingredient information."""
    name: str
    health_risk: str  # "low", "medium", "high", "unknown"
    health_concerns: List[str]
    environmental_impact: str  # "low", "medium", "high", "unknown"
    environmental_concerns: List[str]
    processing_level: str  # "minimal", "processed", "ultra_processed", "unknown"
    is_additive: bool
    is_allergen: bool
    sustainability_score: float  # 0-100
    carbon_footprint: Optional[float]  # kg CO2 per kg
    water_footprint: Optional[float]  # liters per kg
    description: str
    sources: List[str]  # Data sources


# Comprehensive ingredient database
INGREDIENT_DATABASE = {
    # Additives and preservatives
    "sodium nitrite": IngredientInfo(
        name="sodium nitrite",
        health_risk="high",
        health_concerns=["Linked to cancer risk", "May form nitrosamines"],
        environmental_impact="low",
        environmental_concerns=[],
        processing_level="ultra_processed",
        is_additive=True,
        is_allergen=False,
        sustainability_score=30.0,
        carbon_footprint=2.5,
        water_footprint=150.0,
        description="Preservative used in processed meats",
        sources=["WHO", "IARC"],
    ),
    "sodium nitrate": IngredientInfo(
        name="sodium nitrate",
        health_risk="high",
        health_concerns=["Linked to cancer risk", "May form nitrosamines"],
        environmental_impact="low",
        environmental_concerns=[],
        processing_level="ultra_processed",
        is_additive=True,
        is_allergen=False,
        sustainability_score=30.0,
        carbon_footprint=2.5,
        water_footprint=150.0,
        description="Preservative used in processed foods",
        sources=["WHO", "IARC"],
    ),
    "monosodium glutamate": IngredientInfo(
        name="monosodium glutamate",
        health_risk="medium",
        health_concerns=["May cause headaches in sensitive individuals", "MSG sensitivity"],
        environmental_impact="low",
        environmental_concerns=[],
        processing_level="processed",
        is_additive=True,
        is_allergen=False,
        sustainability_score=50.0,
        carbon_footprint=1.8,
        water_footprint=200.0,
        description="Flavor enhancer",
        sources=["FDA"],
    ),
    "msg": IngredientInfo(
        name="msg",
        health_risk="medium",
        health_concerns=["May cause headaches in sensitive individuals", "MSG sensitivity"],
        environmental_impact="low",
        environmental_concerns=[],
        processing_level="processed",
        is_additive=True,
        is_allergen=False,
        sustainability_score=50.0,
        carbon_footprint=1.8,
        water_footprint=200.0,
        description="Flavor enhancer (monosodium glutamate)",
        sources=["FDA"],
    ),
    "aspartame": IngredientInfo(
        name="aspartame",
        health_risk="medium",
        health_concerns=["Artificial sweetener", "Potential metabolic effects"],
        environmental_impact="low",
        environmental_concerns=["Synthetic production"],
        processing_level="ultra_processed",
        is_additive=True,
        is_allergen=False,
        sustainability_score=40.0,
        carbon_footprint=3.2,
        water_footprint=180.0,
        description="Artificial sweetener",
        sources=["FDA", "EFSA"],
    ),
    "high fructose corn syrup": IngredientInfo(
        name="high fructose corn syrup",
        health_risk="high",
        health_concerns=["Linked to obesity", "Diabetes risk", "Metabolic syndrome"],
        environmental_impact="high",
        environmental_concerns=["High water usage", "Corn monoculture", "Pesticide use"],
        processing_level="ultra_processed",
        is_additive=False,
        is_allergen=False,
        sustainability_score=25.0,
        carbon_footprint=4.5,
        water_footprint=1200.0,
        description="Highly processed sweetener",
        sources=["USDA", "Environmental studies"],
    ),
    "hfcs": IngredientInfo(
        name="hfcs",
        health_risk="high",
        health_concerns=["Linked to obesity", "Diabetes risk", "Metabolic syndrome"],
        environmental_impact="high",
        environmental_concerns=["High water usage", "Corn monoculture", "Pesticide use"],
        processing_level="ultra_processed",
        is_additive=False,
        is_allergen=False,
        sustainability_score=25.0,
        carbon_footprint=4.5,
        water_footprint=1200.0,
        description="Highly processed sweetener (high fructose corn syrup)",
        sources=["USDA", "Environmental studies"],
    ),
    "carrageenan": IngredientInfo(
        name="carrageenan",
        health_risk="medium",
        health_concerns=["May cause digestive issues", "Inflammation concerns"],
        environmental_impact="low",
        environmental_concerns=["Seaweed harvesting"],
        processing_level="processed",
        is_additive=True,
        is_allergen=False,
        sustainability_score=60.0,
        carbon_footprint=1.2,
        water_footprint=50.0,
        description="Thickener derived from seaweed",
        sources=["FDA"],
    ),
    "hydrogenated oil": IngredientInfo(
        name="hydrogenated oil",
        health_risk="high",
        health_concerns=["Trans fats", "Heart disease risk", "Cholesterol increase"],
        environmental_impact="medium",
        environmental_concerns=["Palm oil deforestation", "High processing"],
        processing_level="ultra_processed",
        is_additive=False,
        is_allergen=False,
        sustainability_score=35.0,
        carbon_footprint=5.2,
        water_footprint=800.0,
        description="Contains trans fats",
        sources=["WHO", "AHA"],
    ),
    "partially hydrogenated oil": IngredientInfo(
        name="partially hydrogenated oil",
        health_risk="high",
        health_concerns=["Trans fats", "Heart disease risk", "Cholesterol increase"],
        environmental_impact="medium",
        environmental_concerns=["Palm oil deforestation", "High processing"],
        processing_level="ultra_processed",
        is_additive=False,
        is_allergen=False,
        sustainability_score=35.0,
        carbon_footprint=5.2,
        water_footprint=800.0,
        description="Contains trans fats",
        sources=["WHO", "AHA"],
    ),
    # Common allergens
    "milk": IngredientInfo(
        name="milk",
        health_risk="low",
        health_concerns=["Lactose intolerance", "Dairy allergy"],
        environmental_impact="high",
        environmental_concerns=["High methane emissions", "Water usage", "Land use"],
        processing_level="minimal",
        is_additive=False,
        is_allergen=True,
        sustainability_score=45.0,
        carbon_footprint=3.2,
        water_footprint=1050.0,
        description="Dairy product",
        sources=["FAO", "Environmental studies"],
    ),
    "soy": IngredientInfo(
        name="soy",
        health_risk="low",
        health_concerns=["Soy allergy"],
        environmental_impact="medium",
        environmental_concerns=["Deforestation", "GMO concerns", "Pesticide use"],
        processing_level="processed",
        is_additive=False,
        is_allergen=True,
        sustainability_score=55.0,
        carbon_footprint=2.1,
        water_footprint=2145.0,
        description="Legume, common allergen",
        sources=["FAO"],
    ),
    "palm oil": IngredientInfo(
        name="palm oil",
        health_risk="medium",
        health_concerns=["High saturated fat"],
        environmental_impact="high",
        environmental_concerns=["Deforestation", "Habitat destruction", "Biodiversity loss"],
        processing_level="processed",
        is_additive=False,
        is_allergen=False,
        sustainability_score=20.0,
        carbon_footprint=7.5,
        water_footprint=5000.0,
        description="High environmental impact oil",
        sources=["WWF", "Environmental studies"],
    ),
    # Natural ingredients (for comparison)
    "organic cane sugar": IngredientInfo(
        name="organic cane sugar",
        health_risk="medium",
        health_concerns=["High sugar content"],
        environmental_impact="medium",
        environmental_concerns=["Water usage", "Land use"],
        processing_level="processed",
        is_additive=False,
        is_allergen=False,
        sustainability_score=50.0,
        carbon_footprint=1.8,
        water_footprint=1500.0,
        description="Organic sweetener",
        sources=["USDA"],
    ),
    "sea salt": IngredientInfo(
        name="sea salt",
        health_risk="low",
        health_concerns=["High sodium"],
        environmental_impact="low",
        environmental_concerns=["Mining impact"],
        processing_level="minimal",
        is_additive=False,
        is_allergen=False,
        sustainability_score=70.0,
        carbon_footprint=0.5,
        water_footprint=10.0,
        description="Natural salt",
        sources=["USDA"],
    ),
}


def normalize_ingredient_name(ingredient: str) -> str:
    """Normalize ingredient name for database lookup."""
    # Remove common prefixes/suffixes
    normalized = ingredient.lower().strip()
    normalized = normalized.replace("(", "").replace(")", "")
    normalized = normalized.replace("[", "").replace("]", "")
    
    # Remove common words
    words_to_remove = ["organic", "natural", "pure", "raw", "refined", "unrefined"]
    for word in words_to_remove:
        normalized = normalized.replace(word, "").strip()
    
    return normalized.strip()


def lookup_ingredient_local(ingredient: str) -> Optional[IngredientInfo]:
    """Look up ingredient in local database."""
    normalized = normalize_ingredient_name(ingredient)
    
    # Direct match
    if normalized in INGREDIENT_DATABASE:
        return INGREDIENT_DATABASE[normalized]
    
    # Partial match
    for db_name, info in INGREDIENT_DATABASE.items():
        if db_name in normalized or normalized in db_name:
            return info
    
    # Check for E-numbers
    import re
    e_match = re.search(r'\be\d{3,4}\b', normalized)
    if e_match:
        e_code = e_match.group(0).upper()
        # Map common E-numbers
        e_mappings = {
            "E250": "sodium nitrite",
            "E251": "sodium nitrate",
            "E621": "monosodium glutamate",
            "E951": "aspartame",
            "E952": "saccharin",
        }
        if e_code in e_mappings:
            mapped_name = e_mappings[e_code]
            if mapped_name in INGREDIENT_DATABASE:
                return INGREDIENT_DATABASE[mapped_name]
    
    return None


def lookup_ingredient_api(ingredient: str) -> Optional[Dict[str, Any]]:
    """Look up ingredient from third-party API."""
    if not INGREDIENT_API_URL:
        return None
    
    try:
        headers = {}
        if INGREDIENT_API_KEY:
            headers["Authorization"] = f"Bearer {INGREDIENT_API_KEY}"
        
        params = {"ingredient": ingredient}
        response = requests.get(
            INGREDIENT_API_URL,
            params=params,
            headers=headers,
            timeout=5,
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            logger.warning(f"API returned status {response.status_code} for {ingredient}")
            return None
    except Exception as e:
        logger.error(f"Error fetching ingredient from API: {e}")
        return None


def analyze_ingredients_comprehensive(
    ingredients: List[str], use_api: bool = False
) -> Dict[str, Any]:
    """
    Comprehensive ingredient analysis with health and environmental data.
    
    Args:
        ingredients: List of ingredient names
        use_api: Whether to use third-party API for unknown ingredients
    
    Returns:
        Dictionary with health, environmental, and sustainability analysis
    """
    analyzed = []
    health_risks = []
    environmental_concerns = []
    allergens_found = []
    additives_found = []
    total_carbon = 0.0
    total_water = 0.0
    sustainability_scores = []
    unknown_ingredients = []
    
    for ingredient in ingredients:
        # Look up in local database
        info = lookup_ingredient_local(ingredient)
        
        if info:
            analyzed.append({
                "ingredient": ingredient,
                "name": info.name,
                "health_risk": info.health_risk,
                "health_concerns": info.health_concerns,
                "environmental_impact": info.environmental_impact,
                "environmental_concerns": info.environmental_concerns,
                "processing_level": info.processing_level,
                "is_additive": info.is_additive,
                "is_allergen": info.is_allergen,
                "sustainability_score": info.sustainability_score,
                "carbon_footprint": info.carbon_footprint,
                "water_footprint": info.water_footprint,
                "description": info.description,
                "sources": info.sources,
                "data_source": "local_database",
            })
            
            # Aggregate data
            if info.health_risk in ["high", "medium"]:
                health_risks.extend(info.health_concerns)
            if info.environmental_impact in ["high", "medium"]:
                environmental_concerns.extend(info.environmental_concerns)
            if info.is_allergen:
                allergens_found.append(ingredient)
            if info.is_additive:
                additives_found.append(ingredient)
            if info.carbon_footprint:
                total_carbon += info.carbon_footprint
            if info.water_footprint:
                total_water += info.water_footprint
            sustainability_scores.append(info.sustainability_score)
        else:
            # Try API if enabled
            if use_api:
                try:
                    api_data = lookup_ingredient_api(ingredient)
                    if api_data:
                        analyzed.append({
                            "ingredient": ingredient,
                            "data_source": "api",
                            **api_data,
                        })
                        continue
                except Exception as e:
                    logger.warning(f"API lookup failed for {ingredient}: {e}")
            
            # Unknown ingredient
            unknown_ingredients.append(ingredient)
            analyzed.append({
                "ingredient": ingredient,
                "health_risk": "unknown",
                "health_concerns": [],
                "environmental_impact": "unknown",
                "environmental_concerns": [],
                "processing_level": "unknown",
                "is_additive": False,
                "is_allergen": False,
                "sustainability_score": None,
                "carbon_footprint": None,
                "water_footprint": None,
                "description": "Ingredient not found in database",
                "sources": [],
                "data_source": "unknown",
            })
    
    # Calculate aggregate scores
    avg_sustainability = (
        sum(sustainability_scores) / len(sustainability_scores)
        if sustainability_scores
        else None
    )
    
    # Overall health risk
    health_risk_levels = [a.get("health_risk") for a in analyzed if a.get("health_risk") != "unknown"]
    overall_health_risk = "unknown"
    if "high" in health_risk_levels:
        overall_health_risk = "high"
    elif "medium" in health_risk_levels:
        overall_health_risk = "medium"
    elif "low" in health_risk_levels:
        overall_health_risk = "low"
    
    # Overall environmental impact
    env_impact_levels = [a.get("environmental_impact") for a in analyzed if a.get("environmental_impact") != "unknown"]
    overall_env_impact = "unknown"
    if "high" in env_impact_levels:
        overall_env_impact = "high"
    elif "medium" in env_impact_levels:
        overall_env_impact = "medium"
    elif "low" in env_impact_levels:
        overall_env_impact = "low"
    
    return {
        "ingredients_analyzed": analyzed,
        "summary": {
            "total_ingredients": len(ingredients),
            "known_ingredients": len(ingredients) - len(unknown_ingredients),
            "unknown_ingredients": len(unknown_ingredients),
            "unknown_list": unknown_ingredients,
        },
        "health": {
            "overall_risk": overall_health_risk,
            "health_concerns": list(set(health_risks)),
            "allergens": list(set(allergens_found)),
            "additives": list(set(additives_found)),
        },
        "environmental": {
            "overall_impact": overall_env_impact,
            "concerns": list(set(environmental_concerns)),
            "total_carbon_footprint_kg": round(total_carbon, 2),
            "total_water_footprint_liters": round(total_water, 2),
            "average_sustainability_score": round(avg_sustainability, 2) if avg_sustainability else None,
        },
        "sustainability": {
            "score": round(avg_sustainability, 2) if avg_sustainability else None,
            "grade": (
                "A" if avg_sustainability and avg_sustainability >= 80
                else "B" if avg_sustainability and avg_sustainability >= 60
                else "C" if avg_sustainability and avg_sustainability >= 40
                else "D" if avg_sustainability and avg_sustainability >= 20
                else "F" if avg_sustainability
                else "Unknown"
            ),
        },
    }


def get_environmental_score(ingredient_analysis: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate environmental impact score based on ingredient analysis.
    
    Returns:
        Environmental score (0-100) and detailed breakdown
    """
    env_data = ingredient_analysis.get("environmental", {})
    
    score = 100
    deductions = []
    
    # Carbon footprint penalty
    carbon = env_data.get("total_carbon_footprint_kg", 0)
    if carbon > 10:
        penalty = min((carbon - 10) * 2, 30)
        score -= penalty
        deductions.append(f"High carbon footprint: {carbon} kg CO2")
    elif carbon > 5:
        penalty = min((carbon - 5) * 1, 15)
        score -= penalty
        deductions.append(f"Moderate carbon footprint: {carbon} kg CO2")
    
    # Water footprint penalty
    water = env_data.get("total_water_footprint_liters", 0)
    if water > 5000:
        penalty = min((water - 5000) / 100, 25)
        score -= penalty
        deductions.append(f"High water usage: {water} liters")
    elif water > 2000:
        penalty = min((water - 2000) / 200, 12)
        score -= penalty
        deductions.append(f"Moderate water usage: {water} liters")
    
    # Environmental concerns penalty
    concerns = env_data.get("concerns", [])
    if len(concerns) >= 3:
        score -= 20
        deductions.append(f"Multiple environmental concerns: {len(concerns)}")
    elif len(concerns) >= 1:
        score -= 10
        deductions.append(f"Environmental concerns: {len(concerns)}")
    
    # Overall impact penalty
    overall_impact = env_data.get("overall_impact", "unknown")
    if overall_impact == "high":
        score -= 15
        deductions.append("High overall environmental impact")
    elif overall_impact == "medium":
        score -= 7
        deductions.append("Moderate environmental impact")
    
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
        grade = "F"
    
    return {
        "score": score,
        "grade": grade,
        "breakdown": {
            "carbon_impact": round(carbon, 2),
            "water_impact": round(water, 2),
            "concerns_count": len(concerns),
            "overall_impact_level": overall_impact,
        },
        "deductions": deductions,
        "sustainability_score": env_data.get("average_sustainability_score"),
    }

