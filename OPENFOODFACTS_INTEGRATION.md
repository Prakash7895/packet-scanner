# OpenFoodFacts API Integration

## Overview

The Food Scanner app now integrates with the [Open Food Facts API](https://openfoodfacts.github.io/openfoodfacts-server/api/) to enrich product data with verified information and provide citations for better user reliability.

## Integration Features

### 1. **Pre-AI Data Enrichment**
- Fetches product data from OpenFoodFacts **BEFORE** AI processing
- Enriches AI prompts with verified nutrition and ingredient data
- Provides citations for all OpenFoodFacts data

### 2. **Multiple Lookup Methods**
- **Barcode Lookup** (Primary): Most reliable method
  - Rate limit: 100 req/min
  - Returns comprehensive product data
- **Product Name Search** (Fallback): When barcode unavailable
  - Rate limit: 10 req/min
  - Searches by product name and brand
  - Automatically extracts product name from OCR text

### 3. **Comprehensive Data Extraction**
The integration extracts:
- Product name, brand, categories
- Complete nutrition data (per 100g)
- Full ingredient list (structured and text)
- Nutri-Score (nutritional quality)
- NOVA Group (ultra-processing classification)
- Eco-Score (environmental impact)
- Additives (E-numbers)
- Allergens
- Labels (Organic, Fair Trade, etc.)
- Product images (front, nutrition, ingredients)
- Data quality indicators

### 4. **Citation System**
All OpenFoodFacts data includes:
- Source: "Open Food Facts"
- URL: Direct link to product page
- License: Open Database License (ODbL)
- Data License: Database Contents License (DbCL)
- API URL: For technical reference

## API Compliance

The integration follows OpenFoodFacts API guidelines:

### User-Agent Header
- Format: `AppName/Version (ContactEmail)`
- Configurable via environment variables:
  ```bash
  APP_NAME=FoodScanner
  APP_VERSION=1.0.0
  CONTACT_EMAIL=your-email@example.com
  ```

### Rate Limits Respected
- Product queries: 100 req/min
- Search queries: 10 req/min (used sparingly)
- Proper error handling and logging

### API Version
- Uses API v2 (current stable version)
- Endpoint: `https://world.openfoodfacts.org/api/v2/`

## Data Flow

```
1. OCR Extraction
   ↓
2. OpenFoodFacts Lookup (if barcode/product name available)
   ↓
3. AI Analysis (enriched with OpenFoodFacts data)
   ↓
4. Data Merging (OCR + OpenFoodFacts)
   ↓
5. Scoring & Analysis
   ↓
6. Response with Citations
```

## Response Structure

### Citations Field
```json
{
  "citations": {
    "OpenFoodFacts": {
      "source": "Open Food Facts",
      "url": "https://world.openfoodfacts.org/product/1234567890123",
      "api_url": "https://world.openfoodfacts.org/api/v2/product/1234567890123.json",
      "license": "Open Database License (ODbL)",
      "data_license": "Database Contents License (DbCL)"
    }
  }
}
```

### Metadata Field
```json
{
  "metadata": {
    "openfoodfacts_enriched": true,
    "barcode_matched": true,
    "data_sources": {
      "ocr": true,
      "openfoodfacts": true,
      "ingredient_database": true
    }
  }
}
```

## Benefits

### 1. **Improved Accuracy**
- Verified data from OpenFoodFacts database
- Cross-validation between OCR and database
- Fills gaps when OCR is unclear

### 2. **User Reliability**
- Citations for all external data
- Transparent data sources
- License information included

### 3. **Enhanced Features**
- Nutri-Score from OpenFoodFacts
- Eco-Score for environmental impact
- NOVA classification for processing level
- Verified additives and allergens

### 4. **Better AI Performance**
- AI receives verified reference data
- Can validate OCR extraction
- More accurate extraction with context

## Usage Examples

### With Barcode
```bash
curl -X POST "http://localhost:8000/scan" \
  -F "file=@test-images/test1.png" \
  -F "barcode=1234567890123" \
  -F "use_ai_enhancement=true"
```

### Without Barcode (Automatic Search)
```bash
curl -X POST "http://localhost:8000/scan" \
  -F "file=@test-images/test1.png" \
  -F "use_ai_enhancement=true"
```
The app will automatically extract product name from OCR and search OpenFoodFacts.

## Configuration

### Environment Variables
```bash
# Optional: Customize User-Agent
APP_NAME=FoodScanner
APP_VERSION=1.0.0
CONTACT_EMAIL=your-email@example.com
```

### No API Key Required
OpenFoodFacts API is free and open - no authentication needed for read operations.

## Data Quality

### OpenFoodFacts Data Quality Indicators
The integration includes:
- `data_quality_tags`: Quality indicators
- `data_quality_errors_tags`: Known data issues
- `last_modified_t`: Last update timestamp

### Data Priority
1. **OCR Text**: Primary source (what's on the label)
2. **OpenFoodFacts**: Validation and gap-filling
3. **AI Extraction**: Enhanced with both sources

## Error Handling

- Graceful fallback if OpenFoodFacts unavailable
- Continues with OCR-only extraction
- Logs all API errors
- Rate limit awareness

## License Compliance

### OpenFoodFacts Licenses
- **Database**: Open Database License (ODbL)
- **Contents**: Database Contents License (DbCL)
- **Images**: Creative Commons Attribution ShareAlike

All citations include proper license attribution.

## Future Enhancements

1. **Caching**: Cache OpenFoodFacts lookups
2. **Batch Processing**: Multiple products at once
3. **Image Upload**: Contribute to OpenFoodFacts
4. **Data Contribution**: Allow users to improve database
5. **Regional Data**: Location-specific product data

## References

- [OpenFoodFacts API Documentation](https://openfoodfacts.github.io/openfoodfacts-server/api/)
- [API Usage Guidelines](https://openfoodfacts.github.io/openfoodfacts-server/api/#how-to-best-use-the-api)
- [Rate Limits](https://openfoodfacts.github.io/openfoodfacts-server/api/#rate-limits)
- [License Information](https://world.openfoodfacts.org/terms-of-use)

