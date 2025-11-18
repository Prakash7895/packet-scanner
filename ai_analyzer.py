"""
AI-powered analysis module using OpenAI for enhanced parsing and insights.
Uses Named Entity Recognition (NER) and comprehensive AI analysis to extract
all product information, nutrition data, and perform scoring in a single call.

CRITICAL: This module focuses on EXTRACTION ONLY - no data should be invented or hallucinated.
All values must come directly from the OCR text.
"""

import os
import json
import re
from typing import Dict, List, Optional, Any
from openai import OpenAI, AsyncOpenAI
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)

# Initialize OpenAI clients (sync and async)
client = None
async_client = None
if os.getenv("OPENAI_API_KEY"):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    async_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Model configuration - use GPT-4o for accuracy, fallback to mini for cost
PRIMARY_MODEL = "gpt-4o"  # Best accuracy
FALLBACK_MODEL = "gpt-4o-mini"  # Cost-effective fallback


def validate_extracted_nutrition(nutrition: Dict) -> Dict:
    """
    Validate extracted nutrition data to ensure values are reasonable.
    Returns validated dict with None for invalid values.
    """
    validated = {}

    # Reasonable ranges for nutrition values (per serving)
    ranges = {
        "calories": (0, 2000),
        "total_fat": (0, 200),
        "saturated_fat": (0, 100),
        "trans_fat": (0, 50),
        "cholesterol": (0, 1000),  # mg
        "sodium": (0, 5000),  # mg
        "total_carbohydrates": (0, 300),
        "dietary_fiber": (0, 50),
        "sugars": (0, 200),
        "protein": (0, 200),
    }

    for key, (min_val, max_val) in ranges.items():
        value = nutrition.get(key)
        if value is not None:
            try:
                num_value = float(value)
                if min_val <= num_value <= max_val:
                    validated[key] = num_value
                else:
                    logger.warning(
                        f"Nutrition value {key}={num_value} out of range, setting to None"
                    )
                    validated[key] = None
            except (ValueError, TypeError):
                validated[key] = None
        else:
            validated[key] = None

    # Copy non-numeric fields
    for key in ["serving_size", "servings_per_container"]:
        if key in nutrition:
            validated[key] = nutrition[key]

    return validated


def validate_extracted_ingredients(ingredients: List[str]) -> List[str]:
    """
    Validate and clean extracted ingredients list.
    """
    validated = []
    seen = set()

    for ingredient in ingredients:
        if not ingredient or not isinstance(ingredient, str):
            continue

        # Clean ingredient
        ingredient = ingredient.strip()

        # Skip if too short or too long (likely OCR error)
        if len(ingredient) < 2 or len(ingredient) > 200:
            continue

        # Skip if it's just numbers or special characters
        if re.match(r"^[\d\s\-\.]+$", ingredient):
            continue

        # Normalize and deduplicate
        ingredient_lower = ingredient.lower()
        if ingredient_lower not in seen:
            seen.add(ingredient_lower)
            validated.append(ingredient)

    return validated


def enhance_parsing_with_ai(ocr_text: str, parsed_data: Dict) -> Dict:
    """
    Use OpenAI to enhance and validate parsed data.
    Extracts structured information with higher accuracy.
    """
    if not client:
        logger.warning("OpenAI API key not set, skipping AI enhancement")
        return parsed_data

    try:
        prompt = f"""You are a food label analysis expert. Extract structured information from this OCR text.

                OCR Text:
                {ocr_text[:2000]}

                Current parsed data:
                {json.dumps(parsed_data, indent=2)}

                CRITICAL RULES:
                1. ONLY extract information that is EXPLICITLY visible in the OCR text
                2. DO NOT invent, estimate, or guess any values
                3. If a value is not visible, set it to null
                4. Preserve exact values as they appear (do not round unless explicitly shown)

                Please provide a JSON response with:
                1. ingredients: List of all ingredients in order (exactly as shown)
                2. nutrition: Object with calories, total_fat, saturated_fat, trans_fat, cholesterol, sodium, total_carbohydrates, dietary_fiber, sugars, protein (all in grams or standard units) - ONLY if visible
                3. serving_size: String describing serving size (only if visible)
                4. product_name: Product name if visible
                5. brand: Brand name if visible
                6. allergens: List of allergens mentioned (only if explicitly stated)
                7. confidence: Your confidence in the extraction (0-1)

                Return ONLY valid JSON, no additional text."""

        response = client.chat.completions.create(
            model=FALLBACK_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a food label parsing expert. Extract ONLY what is visible. Never invent data. Always return valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,  # Low temperature for consistent parsing
            max_tokens=1000,
        )

        ai_response = response.choices[0].message.content.strip()

        # Try to extract JSON from response
        if "```json" in ai_response:
            ai_response = ai_response.split("```json")[1].split("```")[0].strip()
        elif "```" in ai_response:
            ai_response = ai_response.split("```")[1].split("```")[0].strip()

        ai_data = json.loads(ai_response)

        # Merge AI-enhanced data with existing parsed data
        enhanced = parsed_data.copy()

        if "ingredients" in ai_data and ai_data["ingredients"]:
            enhanced["ingredients"] = validate_extracted_ingredients(
                ai_data["ingredients"]
            )

        if "nutrition" in ai_data:
            if "nutrition" not in enhanced:
                enhanced["nutrition"] = {}
            validated_nutrition = validate_extracted_nutrition(ai_data["nutrition"])
            enhanced["nutrition"].update(validated_nutrition)

        if "allergens" in ai_data:
            enhanced["allergens"] = ai_data.get("allergens", [])

        if "serving_size" in ai_data:
            enhanced["serving_size"] = ai_data["serving_size"]

        if "product_name" in ai_data:
            enhanced["product_name"] = ai_data["product_name"]

        if "brand" in ai_data:
            enhanced["brand"] = ai_data["brand"]

        enhanced["ai_confidence"] = ai_data.get("confidence", 0.5)

        return enhanced

    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse AI response as JSON: {e}")
        return parsed_data
    except Exception as e:
        logger.error(f"Error in AI enhancement: {e}")
        return parsed_data


def analyze_health_risks_with_ai(ingredients: List[str], nutrition: Dict) -> Dict:
    """
    Use AI to analyze health risks, provide explanations, and suggest alternatives.
    This is analysis only - no data extraction.
    """
    if not client:
        return {}

    try:
        prompt = f"""Analyze these food ingredients and nutrition data for health risks.

                Ingredients: {', '.join(ingredients[:50])}

                Nutrition (per serving):
                {json.dumps(nutrition, indent=2)}

                Provide a JSON response with:
                1. health_concerns: List of specific health concerns (e.g., "High in sodium", "Contains artificial preservatives")
                2. risk_level: Overall risk level ("low", "medium", "high")
                3. flagged_ingredients: List of ingredients that are concerning with explanations
                4. alternatives: List of suggested healthier alternatives
                5. explanation: Brief explanation of the health assessment

                Return ONLY valid JSON."""

        response = client.chat.completions.create(
            model=FALLBACK_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a nutrition and food safety expert. Provide health risk analysis based on provided data.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=800,
        )

        ai_response = response.choices[0].message.content.strip()

        # Extract JSON
        if "```json" in ai_response:
            ai_response = ai_response.split("```json")[1].split("```")[0].strip()
        elif "```" in ai_response:
            ai_response = ai_response.split("```")[1].split("```")[0].strip()

        return json.loads(ai_response)

    except Exception as e:
        logger.error(f"Error in AI health risk analysis: {e}")
        return {}


async def comprehensive_ai_analysis(
    ocr_text: str,
    ocr_quality: Optional[Dict] = None,
    openfoodfacts_data: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    Comprehensive AI-powered analysis using NER to extract all product information,
    nutrition data. Scoring is done separately using deterministic algorithms.

    CRITICAL: This function ONLY extracts data from OCR text. It does NOT invent or estimate values.
    All nutrition values, ingredients, and product info must be explicitly visible in the text.

    Args:
        ocr_text: Raw OCR text from the food label
        ocr_quality: Optional OCR quality metrics
        openfoodfacts_data: Optional product data from OpenFoodFacts API for enrichment and citations

    Returns:
        Dictionary containing:
        - parsed: ingredients, nutrition, product_info, allergens (EXTRACTION ONLY)
        - extraction_confidence: Per-field confidence scores
        - ai_analysis: health_concerns, risk_level, flagged_ingredients, explanation (ANALYSIS ONLY)
        - overall_confidence: Overall confidence in extraction
    """
    if not async_client:
        logger.warning("OpenAI API key not set, cannot perform AI analysis")
        return {
            "parsed": {
                "ingredients": [],
                "nutrition": {},
                "product_info": {},
                "allergens": [],
            },
            "extraction_confidence": {},
            "ai_analysis": {},
            "overall_confidence": 0.0,
            "error": "OpenAI API key not configured",
        }

    try:
        # Define the JSON schema for structured output - EXTRACTION ONLY
        json_schema = {
            "type": "object",
            "properties": {
                "parsed": {
                    "type": "object",
                    "properties": {
                        "ingredients": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of ALL ingredients in order of appearance. Extract EXACTLY as shown. Do not add, remove, or modify.",
                        },
                        "nutrition": {
                            "type": "object",
                            "properties": {
                                "calories": {
                                    "type": ["number", "null"],
                                    "description": "Calories per serving - ONLY if explicitly visible. Use null if not found.",
                                },
                                "total_fat": {
                                    "type": ["number", "null"],
                                    "description": "Total fat in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "saturated_fat": {
                                    "type": ["number", "null"],
                                    "description": "Saturated fat in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "trans_fat": {
                                    "type": ["number", "null"],
                                    "description": "Trans fat in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "cholesterol": {
                                    "type": ["number", "null"],
                                    "description": "Cholesterol in mg - ONLY if explicitly visible. Use null if not found.",
                                },
                                "sodium": {
                                    "type": ["number", "null"],
                                    "description": "Sodium in mg - ONLY if explicitly visible. Use null if not found.",
                                },
                                "total_carbohydrates": {
                                    "type": ["number", "null"],
                                    "description": "Total carbs in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "dietary_fiber": {
                                    "type": ["number", "null"],
                                    "description": "Dietary fiber in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "sugars": {
                                    "type": ["number", "null"],
                                    "description": "Sugars in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "protein": {
                                    "type": ["number", "null"],
                                    "description": "Protein in grams - ONLY if explicitly visible. Use null if not found.",
                                },
                                "serving_size": {
                                    "type": ["string", "null"],
                                    "description": "Serving size description - ONLY if explicitly visible. Use null if not found.",
                                },
                                "servings_per_container": {
                                    "type": ["number", "null"],
                                    "description": "Number of servings per container - ONLY if explicitly visible. Use null if not found.",
                                },
                            },
                        },
                        "product_info": {
                            "type": "object",
                            "properties": {
                                "product_name": {"type": ["string", "null"]},
                                "brand": {"type": ["string", "null"]},
                                "barcode": {"type": ["string", "null"]},
                            },
                        },
                        "allergens": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of allergens ONLY if explicitly mentioned (milk, eggs, peanuts, tree nuts, soy, wheat, fish, shellfish, sesame). Do not infer.",
                        },
                    },
                    "required": [
                        "ingredients",
                        "nutrition",
                        "product_info",
                        "allergens",
                    ],
                },
                "extraction_confidence": {
                    "type": "object",
                    "properties": {
                        "ingredients": {"type": "number", "minimum": 0, "maximum": 1},
                        "nutrition": {"type": "number", "minimum": 0, "maximum": 1},
                        "product_info": {"type": "number", "minimum": 0, "maximum": 1},
                        "allergens": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "description": "Confidence scores for each extraction category (0-1)",
                },
                "ai_analysis": {
                    "type": "object",
                    "properties": {
                        "health_concerns": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific health concerns based on extracted data",
                        },
                        "risk_level": {
                            "type": "string",
                            "enum": ["low", "medium", "high"],
                        },
                        "flagged_ingredients": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "ingredient": {"type": "string"},
                                    "concern": {"type": "string"},
                                },
                            },
                        },
                        "alternatives": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Suggested healthier alternatives",
                        },
                        "explanation": {
                            "type": "string",
                            "description": "Brief explanation of the health assessment",
                        },
                    },
                },
                "overall_confidence": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "description": "Overall confidence in the extraction (0-1)",
                },
            },
            "required": [
                "parsed",
                "extraction_confidence",
                "ai_analysis",
                "overall_confidence",
            ],
        }

        # Build prompt with OpenFoodFacts data if available
        off_context = ""
        if openfoodfacts_data:
            off_context = f"""
                    
                    VERIFIED PRODUCT DATA FROM OPEN FOOD FACTS:
                    (Use this as reference to validate and enrich your extraction, but still prioritize OCR text)
                    
                    Product Name: {openfoodfacts_data.get('product_name', 'N/A')}
                    Brand: {openfoodfacts_data.get('brands', 'N/A')}
                    Categories: {openfoodfacts_data.get('categories', 'N/A')}
                    
                    Nutrition Data (per 100g from OpenFoodFacts):
                    {json.dumps(openfoodfacts_data.get('nutriments', {}), indent=2)}
                    
                    Ingredients (from OpenFoodFacts):
                    {openfoodfacts_data.get('ingredients_text', 'N/A')}
                    
                    Nutri-Score: {openfoodfacts_data.get('nutri_score', 'N/A')}
                    NOVA Group (Ultra-processing): {openfoodfacts_data.get('nova_group', 'N/A')}
                    Eco-Score: {openfoodfacts_data.get('ecoscore_grade', 'N/A')}
                    Additives: {', '.join(openfoodfacts_data.get('additives', []))}
                    Allergens: {', '.join(openfoodfacts_data.get('allergens', []))}
                    
                    Citation: {openfoodfacts_data.get('citation', {}).get('url', 'N/A')}
                    Source: Open Food Facts (https://world.openfoodfacts.org)
                    License: Open Database License (ODbL)
                    
                    IMPORTANT: Use OpenFoodFacts data to:
                    - Validate extracted values from OCR
                    - Fill gaps where OCR is unclear (but mark as from OpenFoodFacts)
                    - Cross-reference ingredients and nutrition values
                    - Still prioritize OCR text when both are available
                    """

        prompt = f"""You are an expert food label analyst. Your task is to EXTRACT information from the OCR text below.

                    CRITICAL EXTRACTION RULES:
                    1. ONLY extract information that is EXPLICITLY visible in the OCR text
                    2. DO NOT invent, estimate, guess, or infer any values
                    3. DO NOT use your knowledge to fill in missing information
                    4. If a value is not visible, use null (not 0, not an estimate)
                    5. Preserve exact values as they appear - do not round or modify
                    6. For ingredients, extract EXACTLY as listed, in the exact order shown
                    7. For nutrition, extract ONLY the values explicitly stated
                    8. For allergens, include ONLY if explicitly mentioned (not inferred from ingredients)
                    {off_context}
                    
                    OCR Text:
                    {ocr_text[:4000]}

                    EXTRACTION TASKS:
                    1. **Ingredients**: Extract the complete ingredient list in order. Copy exactly as shown.
                    2. **Nutrition Facts**: Extract ONLY values that are explicitly visible. Use null for missing values.
                    3. **Product Info**: Extract product name and brand if visible.
                    4. **Allergens**: Extract ONLY if explicitly stated (e.g., "Contains: milk, soy").

                    ANALYSIS TASKS (based on extracted data only):
                    1. **Health Concerns**: Identify health concerns based on the extracted nutrition and ingredients
                    2. **Risk Level**: Assess overall risk (low/medium/high) based on extracted data
                    3. **Flagged Ingredients**: Identify concerning ingredients with explanations
                    4. **Alternatives**: Suggest healthier alternatives

                    IMPORTANT: 
                    - Extraction confidence should reflect how clearly the information appears in the OCR text
                    - If OCR text is unclear or incomplete, set lower confidence scores
                    - Never set confidence to 1.0 if the OCR text is ambiguous

                    Return the complete analysis in the specified JSON format."""

        # Try structured output first (OpenAI API with structured outputs)
        model_to_use = PRIMARY_MODEL
        try:
            # Check if beta API is available
            if hasattr(async_client, "beta") and hasattr(
                async_client.beta.chat.completions, "parse"
            ):
                response = await async_client.beta.chat.completions.parse(
                    model=model_to_use,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a food label extraction expert. Extract ONLY what is visible. Never invent data. Never estimate. Use null for missing values. Always return valid, complete JSON matching the schema exactly.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "food_analysis",
                            "strict": True,
                            "schema": json_schema,
                        },
                    },
                    temperature=0.0,  # Zero temperature for maximum accuracy and consistency
                    max_tokens=4000,
                )
                result = response.choices[0].message.parsed
            else:
                raise AttributeError("Beta API not available")
        except (AttributeError, TypeError, Exception) as e:
            # Fallback to JSON mode if structured outputs not available
            logger.info(
                f"Using JSON mode fallback with {FALLBACK_MODEL}: {type(e).__name__}: {e}"
            )
            model_to_use = FALLBACK_MODEL
            response = await async_client.chat.completions.create(
                model=model_to_use,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a food label extraction expert. Extract ONLY what is visible. Never invent data. Never estimate. Use null for missing values. Always return valid, complete JSON matching the specified schema exactly. Return ONLY JSON, no markdown, no code blocks.",
                    },
                    {
                        "role": "user",
                        "content": prompt
                        + "\n\nReturn the response as valid JSON matching this schema: "
                        + json.dumps(json_schema, indent=2),
                    },
                ],
                response_format={"type": "json_object"},
                temperature=0.0,  # Zero temperature for maximum accuracy
                max_tokens=4000,
            )

            ai_response = response.choices[0].message.content.strip()
            # Clean up markdown code blocks if present
            if "```json" in ai_response:
                ai_response = ai_response.split("```json")[1].split("```")[0].strip()
            elif "```" in ai_response:
                ai_response = ai_response.split("```")[1].split("```")[0].strip()

            try:
                result = json.loads(ai_response)
            except json.JSONDecodeError as json_err:
                logger.error(f"Failed to parse JSON response: {json_err}")
                logger.error(f"Response was: {ai_response[:500]}")
                raise

        # Validate extracted data
        if "parsed" in result:
            # Validate nutrition data
            if "nutrition" in result["parsed"]:
                result["parsed"]["nutrition"] = validate_extracted_nutrition(
                    result["parsed"]["nutrition"]
                )

            # Validate ingredients
            if "ingredients" in result["parsed"]:
                result["parsed"]["ingredients"] = validate_extracted_ingredients(
                    result["parsed"]["ingredients"]
                )

        # Add OCR quality to confidence calculation if available
        if ocr_quality and ocr_quality.get("passed", False):
            # Boost confidence if OCR quality is good
            base_confidence = result.get("overall_confidence", 0.7)
            result["overall_confidence"] = min(1.0, base_confidence + 0.1)

        logger.info(
            f"AI analysis completed with model {model_to_use}, confidence: {result.get('overall_confidence', 0):.2f}"
        )
        return result

    except Exception as e:
        logger.error(f"Error in comprehensive AI analysis: {e}", exc_info=True)
        # Return fallback structure
        return {
            "parsed": {
                "ingredients": [],
                "nutrition": {},
                "product_info": {},
                "allergens": [],
            },
            "extraction_confidence": {
                "ingredients": 0.0,
                "nutrition": 0.0,
                "product_info": 0.0,
                "allergens": 0.0,
            },
            "ai_analysis": {
                "health_concerns": [],
                "risk_level": "medium",
                "flagged_ingredients": [],
                "alternatives": [],
                "explanation": f"Analysis failed: {str(e)}",
            },
            "overall_confidence": 0.0,
            "error": str(e),
        }
