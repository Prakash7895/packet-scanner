"""
Product matching module using OpenFoodFacts API for barcode lookup and product search.
Follows OpenFoodFacts API guidelines: https://openfoodfacts.github.io/openfoodfacts-server/api/
"""
import os
import requests
from typing import Dict, Optional, Any, List
import logging
from urllib.parse import quote

logger = logging.getLogger(__name__)

# OpenFoodFacts API endpoints (v2 is current stable version)
OPENFOODFACTS_API_BASE = "https://world.openfoodfacts.org/api/v2"
OPENFOODFACTS_PRODUCT_URL = f"{OPENFOODFACTS_API_BASE}/product/{{barcode}}.json"
OPENFOODFACTS_SEARCH_URL = f"{OPENFOODFACTS_API_BASE}/cgi/search.pl"

# User-Agent as per API guidelines: AppName/Version (ContactEmail)
APP_NAME = os.getenv("APP_NAME", "FoodScanner")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "foodscanner@example.com")
USER_AGENT = f"{APP_NAME}/{APP_VERSION} ({CONTACT_EMAIL})"


def lookup_product_by_barcode(barcode: str) -> Optional[Dict[str, Any]]:
    """
    Lookup product information from OpenFoodFacts API using barcode.
    Follows API guidelines: https://openfoodfacts.github.io/openfoodfacts-server/api/
    
    Args:
        barcode: Product barcode (EAN-13, UPC, etc.)
    
    Returns:
        Dictionary with product data, citations, and source information or None if not found
    """
    if not barcode or not barcode.strip():
        return None
    
    barcode = barcode.strip()
    
    try:
        url = OPENFOODFACTS_PRODUCT_URL.format(barcode=barcode)
        headers = {"User-Agent": USER_AGENT}
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get('status') == 1 and 'product' in data:
            product = data['product']
            
            # Extract comprehensive information with citations
            result = {
                'barcode': barcode,
                'product_name': product.get('product_name', ''),
                'brands': product.get('brands', ''),
                'categories': product.get('categories', ''),
                'ingredients_text': product.get('ingredients_text', ''),
                'ingredients': product.get('ingredients', []),  # Structured ingredients
                'nutriments': product.get('nutriments', {}),
                'nutrition_grades': product.get('nutrition_grades', ''),
                'nutri_score': product.get('nutriscore_grade', ''),  # Nutri-Score
                'nova_group': product.get('nova_group', ''),  # Ultra-processed classification
                'nova_score': product.get('nova_groups', ''),  # NOVA score
                'ecoscore_grade': product.get('ecoscore_grade', ''),
                'ecoscore_score': product.get('ecoscore_score', ''),
                'additives': product.get('additives_tags', []),  # E-numbers
                'allergens': product.get('allergens_tags', []),
                'labels': product.get('labels_tags', []),  # Organic, Fair Trade, etc.
                'image_url': product.get('image_url', ''),
                'image_front_url': product.get('image_front_url', ''),
                'image_nutrition_url': product.get('image_nutrition_url', ''),
                'image_ingredients_url': product.get('image_ingredients_url', ''),
                'data_quality_tags': product.get('data_quality_tags', []),
                'data_quality_errors_tags': product.get('data_quality_errors_tags', []),
                'last_modified_t': product.get('last_modified_t', ''),
                'source': 'OpenFoodFacts',
                'citation': {
                    'source': 'Open Food Facts',
                    'url': f'https://world.openfoodfacts.org/product/{barcode}',
                    'api_url': url,
                    'license': 'Open Database License (ODbL)',
                    'data_license': 'Database Contents License (DbCL)',
                },
            }
            
            logger.info(f"Successfully fetched product data from OpenFoodFacts for barcode: {barcode}")
            return result
        else:
            logger.info(f"Product not found for barcode: {barcode}")
            return None
            
    except requests.exceptions.RequestException as e:
        logger.warning(f"Error fetching product from OpenFoodFacts: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in product lookup: {e}")
        return None


def search_product_by_name(
    product_name: str, brand: Optional[str] = None, limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Search for products by name using OpenFoodFacts API.
    Note: Rate limit is 10 req/min for search queries.
    
    Args:
        product_name: Product name to search for
        brand: Optional brand name to narrow search
        limit: Maximum number of results (default: 5)
    
    Returns:
        List of product dictionaries with basic info
    """
    if not product_name or not product_name.strip():
        return []
    
    try:
        # Build search query
        search_terms = [f"product_name:{quote(product_name)}"]
        if brand:
            search_terms.append(f"brands:{quote(brand)}")
        
        params = {
            "action": "process",
            "search_terms": " ".join(search_terms),
            "page_size": limit,
            "json": 1,
            "fields": "code,product_name,brands,categories,nutriments,nutriscore_grade,nova_group,ecoscore_grade",
        }
        
        headers = {"User-Agent": USER_AGENT}
        response = requests.get(
            OPENFOODFACTS_SEARCH_URL, params=params, headers=headers, timeout=5
        )
        response.raise_for_status()
        
        data = response.json()
        products = []
        
        if 'products' in data:
            for product in data['products'][:limit]:
                if product.get('code'):
                    products.append({
                        'barcode': product.get('code'),
                        'product_name': product.get('product_name', ''),
                        'brands': product.get('brands', ''),
                        'categories': product.get('categories', ''),
                        'nutriments': product.get('nutriments', {}),
                        'nutri_score': product.get('nutriscore_grade', ''),
                        'nova_group': product.get('nova_group', ''),
                        'ecoscore_grade': product.get('ecoscore_grade', ''),
                        'source': 'OpenFoodFacts',
                        'match_type': 'search',
                    })
        
        logger.info(f"Found {len(products)} products matching '{product_name}'")
        return products
        
    except requests.exceptions.RequestException as e:
        logger.warning(f"Error searching products from OpenFoodFacts: {e}")
        return []
    except Exception as e:
        logger.error(f"Unexpected error in product search: {e}")
        return []


def enrich_ocr_data_with_product(ocr_data: Dict, product_data: Dict) -> Dict:
    """
    Enrich OCR-parsed data with product database information.
    Merges nutrition data, ingredients, and other fields with citations.
    """
    enriched = ocr_data.copy()
    
    # Merge ingredients (prefer OCR if available, fallback to DB)
    if not enriched.get('ingredients') and product_data.get('ingredients_text'):
        # Parse ingredients from product data
        ingredients_text = product_data['ingredients_text']
        # Simple split - could be enhanced
        enriched['ingredients'] = [
            ing.strip() 
            for ing in ingredients_text.split(',') 
            if ing.strip()
        ]
        enriched['ingredients_source'] = 'OpenFoodFacts'
    
    # Use structured ingredients if available
    if product_data.get('ingredients') and not enriched.get('ingredients'):
        enriched['ingredients'] = [
            ing.get('text', '') for ing in product_data['ingredients'] if ing.get('text')
        ]
        enriched['ingredients_source'] = 'OpenFoodFacts'
    
    # Merge nutrition data (convert from per 100g to per serving if needed)
    if product_data.get('nutriments'):
        nutriments = product_data['nutriments']
        nutrition = enriched.get('nutrition', {})
        
        # Map OpenFoodFacts fields to our format
        # Note: OpenFoodFacts uses per 100g, we may need to convert
        mapping = {
            'energy-kcal_100g': 'calories',
            'energy-kcal_value': 'calories',  # Alternative field
            'fat_100g': 'total_fat',
            'fat_value': 'total_fat',
            'saturated-fat_100g': 'saturated_fat',
            'saturated-fat_value': 'saturated_fat',
            'trans-fat_100g': 'trans_fat',
            'trans-fat_value': 'trans_fat',
            'cholesterol_100g': 'cholesterol',
            'cholesterol_value': 'cholesterol',
            'sodium_100g': 'sodium',
            'sodium_value': 'sodium',
            'carbohydrates_100g': 'total_carbohydrates',
            'carbohydrates_value': 'total_carbohydrates',
            'fiber_100g': 'dietary_fiber',
            'fiber_value': 'dietary_fiber',
            'sugars_100g': 'sugars',
            'sugars_value': 'sugars',
            'proteins_100g': 'protein',
            'proteins_value': 'protein',
        }
        
        for off_key, our_key in mapping.items():
            if off_key in nutriments and not nutrition.get(our_key):
                value = nutriments[off_key]
                # Convert sodium from g to mg if needed
                if our_key == 'sodium' and value and value < 100:
                    value = value * 1000  # Assume it's in grams, convert to mg
                nutrition[our_key] = value
        
        enriched['nutrition'] = nutrition
        enriched['nutrition_source'] = 'OpenFoodFacts'
    
    # Add product metadata with citations
    enriched['product_metadata'] = {
        'brand': product_data.get('brands', ''),
        'product_name': product_data.get('product_name', ''),
        'categories': product_data.get('categories', ''),
        'nova_group': product_data.get('nova_group'),  # Ultra-processed score
        'nova_score': product_data.get('nova_score'),
        'nutrition_grades': product_data.get('nutrition_grades', ''),
        'nutri_score': product_data.get('nutri_score', ''),
        'ecoscore_grade': product_data.get('ecoscore_grade', ''),
        'ecoscore_score': product_data.get('ecoscore_score', ''),
        'additives': product_data.get('additives', []),
        'allergens': product_data.get('allergens', []),
        'labels': product_data.get('labels', []),
        'image_url': product_data.get('image_url', ''),
        'data_quality_tags': product_data.get('data_quality_tags', []),
        'citation': product_data.get('citation', {}),
    }
    
    # Add citation information
    enriched['citations'] = {
        'OpenFoodFacts': product_data.get('citation', {
            'source': 'Open Food Facts',
            'url': f"https://world.openfoodfacts.org/product/{product_data.get('barcode', '')}",
            'license': 'Open Database License (ODbL)',
        })
    }
    
    return enriched


def get_product_data_for_ai(
    barcode: Optional[str] = None,
    product_name: Optional[str] = None,
    brand: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Get product data from OpenFoodFacts to enrich AI prompts.
    Tries barcode first, then searches by name if barcode not available.
    
    Args:
        barcode: Product barcode (preferred method)
        product_name: Product name for search fallback
        brand: Brand name for search
    
    Returns:
        Product data dictionary with citations or None
    """
    # Try barcode lookup first (most reliable)
    if barcode:
        product_data = lookup_product_by_barcode(barcode)
        if product_data:
            return product_data
    
    # Fallback to name search (rate limited: 10 req/min)
    if product_name:
        search_results = search_product_by_name(product_name, brand, limit=1)
        if search_results:
            # Get full product data using the barcode from search
            barcode_from_search = search_results[0].get('barcode')
            if barcode_from_search:
                return lookup_product_by_barcode(barcode_from_search)
    
    return None

