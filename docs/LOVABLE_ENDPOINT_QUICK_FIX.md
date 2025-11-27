# Lovable Endpoint Quick Fix

## The Problem

**Error:** `invalid input syntax for type integer: "cloudinary.com"`

The frontend is sending the domain string as `company_id` instead of the actual integer ID from the database.

## The Issue

```json
// ❌ WRONG - Frontend sending domain as company_id
{
  "company_id": "cloudinary.com",
  "saas_data": {...}
}
```

The database expects `company_id` to be an integer, but receives a string.

## The Solution

### Option 1: Use Integer ID (Recommended)
```json
// ✅ CORRECT - Use integer ID from database
{
  "company_id": 123,
  "saas_data": {...}
}
```

**How to get the ID:**
1. Call `/api/companies` endpoint
2. Find your company in the response
3. Use the `id` field (integer) as `company_id`

### Option 2: Use Domain Parameter
```json
// ✅ ALTERNATIVE - Use domain instead of company_id
{
  "domain": "cloudinary.com",
  "saas_data": {...}
}
```

## Frontend Implementation

```javascript
// Get company ID from companies endpoint
const response = await fetch('/api/companies');
const data = await response.json();
const company = data.companies.find(c => c.domain === 'cloudinary.com');

// Use the integer ID
const lovableResponse = await fetch('/generate-lovable-prompt', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    company_id: company.id, // Integer, not string
    saas_data: {...}
  })
});
```

## Common Mistakes

1. **Using domain as company_id**: `"company_id": "cloudinary.com"` ❌
2. **Missing company_id**: Forgetting to include the parameter ❌
3. **Invalid ID**: Using a non-existent company ID ❌

## Quick Test

Test with a known company ID:
```bash
curl -X POST /generate-lovable-prompt \
  -H "Content-Type: application/json" \
  -d '{
    "company_id": 1,
    "saas_data": {"test": "data"}
  }'
```
