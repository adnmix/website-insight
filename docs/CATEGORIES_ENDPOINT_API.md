# Categories Endpoint API Documentation

## Overview

The `/api/companies/categories` endpoint provides access to all available company categories with filtering capabilities by business model.

## Endpoint

**URL:** `GET /api/companies/categories`

## Query Parameters

| Parameter | Type | Required | Description | Values |
|-----------|------|----------|-------------|---------|
| `business_model` | string | No | Filter categories by business model | `"B2B"`, `"B2C"`, `"Unknown"` |

## API Calls

### Get All Categories
```javascript
const response = await fetch('/api/companies/categories');
const data = await response.json();
```

### Get B2C Categories Only
```javascript
const response = await fetch('/api/companies/categories?business_model=B2C');
const data = await response.json();
```

### Get B2B Categories Only
```javascript
const response = await fetch('/api/companies/categories?business_model=B2B');
const data = await response.json();
```

### Get Unknown Categories Only
```javascript
const response = await fetch('/api/companies/categories?business_model=Unknown');
const data = await response.json();
```

## Response Structure

```json
{
  "success": true,
  "categories": [
    {
      "category": "AI Image Editing Tools",
      "company_count": 91,
      "business_models": ["B2C", "B2B"]
    },
    {
      "category": "General B2C SaaS",
      "company_count": 17,
      "business_models": ["B2C"]
    }
  ]
}
```

### Response Fields

| Field | Type | Description |
|-------|------|-------------|
| `success` | boolean | API call success status |
| `categories` | array | Array of category objects |
| `category` | string | Category name |
| `company_count` | number | Number of companies in this category |
| `business_models` | array | Array of business models in this category |

## Available Categories Summary

- **Total Categories**: 87
- **B2C Categories**: 7
- **B2B Categories**: 29  
- **Unknown Categories**: 15

## Frontend Helper Functions

### Load Categories
```javascript
async function loadCategories(businessModel = null) {
  const url = businessModel 
    ? `/api/companies/categories?business_model=${businessModel}`
    : '/api/companies/categories';
    
  const response = await fetch(url);
  const data = await response.json();
  
  return data.categories.map(cat => ({
    value: cat.category,
    label: `${cat.category} (${cat.company_count} companies)`,
    count: cat.company_count,
    businessModels: cat.business_models
  }));
}
```

### Error Handling
```javascript
async function fetchCategories(businessModel = null) {
  try {
    const url = businessModel 
      ? `/api/companies/categories?business_model=${businessModel}`
      : '/api/companies/categories';
      
    const response = await fetch(url);
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    
    const data = await response.json();
    
    if (!data.success) {
      throw new Error('Failed to load categories');
    }
    
    return data.categories;
  } catch (error) {
    console.error('Error fetching categories:', error);
    return [];
  }
}
```

### Build Dropdown Options
```javascript
function buildCategoryOptions(categories) {
  return categories.map(cat => ({
    value: cat.category,
    label: `${cat.category} (${cat.company_count})`,
    disabled: cat.company_count === 0
  }));
}
```

## Usage Examples

### React Component
```jsx
function CategoryDropdown({ businessModel, onSelect }) {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    async function loadCategories() {
      setLoading(true);
      try {
        const data = await fetchCategories(businessModel);
        setCategories(data);
      } catch (error) {
        console.error('Error:', error);
      } finally {
        setLoading(false);
      }
    }
    loadCategories();
  }, [businessModel]);

  return (
    <select onChange={(e) => onSelect(e.target.value)} disabled={loading}>
      <option value="">Select Category</option>
      {categories.map(cat => (
        <option key={cat.category} value={cat.category}>
          {cat.category} ({cat.company_count})
        </option>
      ))}
    </select>
  );
}
```

### Vanilla JavaScript
```javascript
// Populate dropdown
async function populateCategoryDropdown(selectElement, businessModel = null) {
  const categories = await fetchCategories(businessModel);
  
  selectElement.innerHTML = '<option value="">Select Category</option>';
  
  categories.forEach(cat => {
    const option = document.createElement('option');
    option.value = cat.category;
    option.textContent = `${cat.category} (${cat.company_count})`;
    selectElement.appendChild(option);
  });
}

// Usage
const select = document.getElementById('category-select');
populateCategoryDropdown(select, 'B2C');
```

## Common Categories

### B2C Categories
- General B2C SaaS (17 companies)
- Ecommerce Software (B2C App) (13 companies)
- Ecommerce Boutique (3 companies)
- Online Course Platforms (2 companies)
- AI Chat Assistants (2 companies)

### B2B Categories
- General B2B SaaS (18 companies)
- Ecommerce Software (B2B) (5 companies)
- Low Code Development Platforms (4 companies)
- B2B SMB (3 companies)

### Unknown Categories
- Unknown (9 companies)
- Payment Gateway SaaS (1 company)
- lifestyle/jewelry_and_luxury_products (1 company)

## Notes

- Categories are sorted by company count (descending)
- Business models array may contain `null` values for uncategorized companies
- All categories use standardized category names
- Response includes company counts for each category
- Supports filtering by business model (B2B/B2C/Unknown)
















