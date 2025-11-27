# Frontend API Documentation - Standardized Categories

## Overview

This documentation covers the updated API endpoints that now use standardized categories. All endpoints have been updated to prioritize the new `standardized_category` field while maintaining backward compatibility.

## Standardized Category Structure

The new standardized category system provides consistent data structure across all companies:

```json
{
  "standardized_category": {
    "name": "AI Image Editing Tools",
    "saas_type": "B2C",
    "source": "forced"
  }
}
```

### Fields:
- **`name`**: The standardized category name (e.g., "AI Image Editing Tools", "General B2C SaaS")
- **`saas_type`**: Business model ("B2B", "B2C", or "Unknown")
- **`source`**: Data source ("forced", "ai_categorisation", "apify")

## API Endpoints

### 1. Get Companies with Filtering

**Endpoint:** `GET /api/companies`

**Query Parameters:**
- `business_model` (optional): "B2B", "B2C", or "Unknown"
- `category` (optional): Category name (e.g., "AI Image Editing Tools")
- `mrr_min` (optional): Minimum MRR value
- `mrr_max` (optional): Maximum MRR value
- `mrr_tranche` (optional): "500k-1m", "1m-3m", "3m-10m", "10m+"
- `sort_by` (optional): "estimated_mrr", "estimated_arr", "monthly_visits", "domain", "company_name", "last_updated", "created_at"
- `sort_order` (optional): "asc" or "desc"
- `limit` (optional): Number of results (default: 20)
- `offset` (optional): Pagination offset (default: 0)

**Example Request:**
```javascript
// Get B2C companies in AI Image Editing Tools category
const response = await fetch('/api/companies?business_model=B2C&category=AI%20Image%20Editing%20Tools&limit=10');
const data = await response.json();
```

**Response Structure:**
```json
{
  "success": true,
  "companies": [
    {
      "id": 482,
      "domain": "adobe.com",
      "company_name": "Adobe",
      "business_category": "AI Image Editing Tools",
      "standardized_category": {
        "name": "AI Image Editing Tools",
        "saas_type": "B2C",
        "source": "forced"
      },
      "saas_type": null,
      "estimated_mrr": 307479125.28,
      "estimated_arr": 3689749503.35,
      "monthly_visits": 315241461,
      "status": "active",
      "created_at": "2025-08-25T15:19:25.395026",
      "last_updated": "2025-08-26T09:57:54.561228"
    }
  ],
  "pagination": {
    "total_count": 1574,
    "limit": 10,
    "offset": 0,
    "has_more": true
  },
  "filters_applied": {
    "business_model": "B2C",
    "category": "AI Image Editing Tools",
    "mrr_min": null,
    "mrr_max": null,
    "mrr_tranche": null
  },
  "sorting": {
    "sort_by": "estimated_mrr",
    "sort_order": "desc"
  }
}
```

### 2. Get Available Categories

**Endpoint:** `GET /api/companies/categories`

**Query Parameters:**
- `business_model` (optional): Filter categories by business model

**Example Request:**
```javascript
// Get all categories
const response = await fetch('/api/companies/categories');
const data = await response.json();

// Get B2C categories only
const response = await fetch('/api/companies/categories?business_model=B2C');
const data = await response.json();
```

**Response Structure:**
```json
{
  "success": true,
  "categories": [
    {
      "category": "AI Image Editing Tools",
      "company_count": 15,
      "business_models": ["B2C", "B2B"]
    },
    {
      "category": "General B2C SaaS",
      "company_count": 234,
      "business_models": ["B2C"]
    }
  ]
}
```

### 3. Analyze Company (with Category)

**Endpoint:** `GET /analyze` (authenticated) or `GET /no_auth_analyze` (unauthenticated)

**Query Parameters:**
- `domain`: Company domain (e.g., "adobe.com")
- `analysis_type`: "combined" (recommended), "ai", or "apify"

**Example Request:**
```javascript
const response = await fetch('/no_auth_analyze?domain=adobe.com&analysis_type=combined');
const data = await response.json();
```

**Response Structure:**
```json
{
  "success": true,
  "domain": "adobe.com",
  "category": {
    "name": "AI Image Editing Tools",
    "saas_type": "B2C",
    "source": "forced"
  },
  "ai_analysis": { /* AI analysis data */ },
  "apify_data": { /* Traffic data */ },
  "estimated_mrr": 307479125.28,
  "estimated_arr": 3689749503.35
}
```

### 4. Get All Companies (Simple List)

**Endpoint:** `GET /companies`

**Response Structure:**
```json
{
  "success": true,
  "data": [
    {
      "id": 482,
      "domain": "adobe.com",
      "company_name": "Adobe",
      "standardized_category": {
        "name": "AI Image Editing Tools",
        "saas_type": "B2C",
        "source": "forced"
      },
      "estimated_mrr": 307479125.28,
      "status": "active"
    }
  ]
}
```

## Frontend Implementation Guide

### 1. Displaying Company Categories

Always use the `standardized_category` field when available, with fallback to `business_category`:

```javascript
function getCompanyCategory(company) {
  if (company.standardized_category && company.standardized_category.name) {
    return {
      name: company.standardized_category.name,
      saas_type: company.standardized_category.saas_type,
      source: company.standardized_category.source
    };
  }
  
  // Fallback to business_category
  return {
    name: company.business_category || 'Unknown',
    saas_type: company.saas_type || 'Unknown',
    source: 'legacy'
  };
}

// Usage
const category = getCompanyCategory(company);
console.log(`${category.name} (${category.saas_type}) - ${category.source}`);
```

### 2. Business Model Filtering

The API now intelligently uses standardized categories for business model filtering:

```javascript
// B2C companies - will include companies with standardized_category.saas_type = "B2C"
const b2cCompanies = await fetch('/api/companies?business_model=B2C');

// B2B companies - will include companies with standardized_category.saas_type = "B2B"
const b2bCompanies = await fetch('/api/companies?business_model=B2B');

// Unknown companies - will include companies with standardized_category.saas_type = "Unknown"
const unknownCompanies = await fetch('/api/companies?business_model=Unknown');
```

### 3. Category Filtering

Category filtering uses the standardized category names:

```javascript
// Filter by specific category
const aiImageCompanies = await fetch('/api/companies?category=AI%20Image%20Editing%20Tools');

// Combined filtering
const b2cAiCompanies = await fetch('/api/companies?business_model=B2C&category=AI%20Image%20Editing%20Tools');
```

### 4. Building Category Dropdowns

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
    count: cat.company_count
  }));
}

// Usage
const allCategories = await loadCategories();
const b2cCategories = await loadCategories('B2C');
```

### 5. Displaying Category Information

```javascript
function renderCategoryInfo(company) {
  const category = getCompanyCategory(company);
  
  return `
    <div class="category-info">
      <span class="category-name">${category.name}</span>
      <span class="category-badge ${category.saas_type.toLowerCase()}">${category.saas_type}</span>
      <span class="category-source">${category.source}</span>
    </div>
  `;
}
```

### 6. Filter State Management

```javascript
class CompanyFilters {
  constructor() {
    this.state = {
      business_model: null,
      category: null,
      mrr_tranche: null,
      sort_by: 'estimated_mrr',
      sort_order: 'desc',
      limit: 20,
      offset: 0
    };
  }
  
  async applyFilters() {
    const params = new URLSearchParams();
    
    Object.entries(this.state).forEach(([key, value]) => {
      if (value !== null && value !== undefined) {
        params.append(key, value);
      }
    });
    
    const response = await fetch(`/api/companies?${params.toString()}`);
    return await response.json();
  }
  
  setFilter(key, value) {
    this.state[key] = value;
    this.state.offset = 0; // Reset pagination when filters change
  }
}
```

## Data Priority System

The API uses this priority system for category and business model data:

1. **Standardized Category** (highest priority)
   - `standardized_category.name` for category
   - `standardized_category.saas_type` for business model
   - `standardized_category.source` for data source

2. **Legacy Fields** (fallback)
   - `business_category` for category
   - `saas_type` for business model

## Migration Notes

- All existing functionality continues to work
- New companies will have `standardized_category` data
- Legacy companies without standardized categories fall back to old fields
- The `business_category` field in responses now reflects the standardized category name when available

## Error Handling

```javascript
async function fetchCompanies(filters = {}) {
  try {
    const params = new URLSearchParams(filters);
    const response = await fetch(`/api/companies?${params.toString()}`);
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    
    const data = await response.json();
    
    if (!data.success) {
      throw new Error(data.error || 'Unknown error');
    }
    
    return data;
  } catch (error) {
    console.error('Error fetching companies:', error);
    // Handle error in UI
    return { companies: [], error: error.message };
  }
}
```

## Best Practices

1. **Always check for standardized_category first**
2. **Use the provided helper functions for consistent data handling**
3. **Handle both new and legacy data formats**
4. **Cache category lists to reduce API calls**
5. **Implement proper error handling and loading states**
6. **Use the pagination data for infinite scrolling or pagination controls**

## Example React Component

```jsx
import React, { useState, useEffect } from 'react';

function CompanyList() {
  const [companies, setCompanies] = useState([]);
  const [filters, setFilters] = useState({});
  const [loading, setLoading] = useState(false);
  
  useEffect(() => {
    fetchCompanies();
  }, [filters]);
  
  async function fetchCompanies() {
    setLoading(true);
    try {
      const params = new URLSearchParams(filters);
      const response = await fetch(`/api/companies?${params.toString()}`);
      const data = await response.json();
      setCompanies(data.companies);
    } catch (error) {
      console.error('Error:', error);
    } finally {
      setLoading(false);
    }
  }
  
  function getCategoryInfo(company) {
    if (company.standardized_category) {
      return company.standardized_category;
    }
    return {
      name: company.business_category || 'Unknown',
      saas_type: company.saas_type || 'Unknown',
      source: 'legacy'
    };
  }
  
  return (
    <div>
      {loading && <div>Loading...</div>}
      {companies.map(company => {
        const category = getCategoryInfo(company);
        return (
          <div key={company.id}>
            <h3>{company.company_name}</h3>
            <p>Category: {category.name} ({category.saas_type})</p>
            <p>MRR: ${company.estimated_mrr?.toLocaleString()}</p>
          </div>
        );
      })}
    </div>
  );
}
```

This documentation provides everything needed to integrate with the updated API endpoints and standardized category system.
