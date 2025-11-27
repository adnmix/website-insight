# No-Auth Analyze Endpoint - cURL Examples

This document provides cURL examples for testing the new `/no_auth_analyze` endpoint without authentication.

## Basic Usage

### 1. Combined Analysis (Default)
```bash
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{
    "website": "notion.so",
    "analysis_type": "combined",
    "force_refresh": false
  }'
```

### 2. AI-Only Analysis
```bash
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{
    "website": "slack.com",
    "analysis_type": "ai",
    "force_refresh": false
  }'
```

### 3. Apify-Only Analysis
```bash
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{
    "website": "figma.com",
    "analysis_type": "apify",
    "force_refresh": false
  }'
```

### 4. Force Fresh Analysis
```bash
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{
    "website": "github.com",
    "analysis_type": "combined",
    "force_refresh": true
  }'
```

## Key Differences from Regular Analyze Endpoint

1. **No Authentication Required**: No `Authorization` header needed
2. **No Token Validation**: No user tokens are checked or consumed
3. **No Search History**: No search history is tracked
4. **Same Functionality**: All analysis types work the same way
5. **Database Operations**: Still saves to database and uses caching

## Response Format

The response format is identical to the regular analyze endpoint, with one additional field:

```json
{
  "success": true,
  "data": { ... },
  "cached": false,
  "domain": "example.com",
  "analysis_type": "combined",
  "no_auth": true,  // <-- This field indicates no-auth was used
  "message": "Combined analysis completed for example.com (NO AUTH)"
}
```

## Testing Different Websites

### SaaS Companies
```bash
# Notion
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{"website": "notion.so", "analysis_type": "combined"}'

# Slack
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{"website": "slack.com", "analysis_type": "combined"}'

# Figma
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{"website": "figma.com", "analysis_type": "combined"}'

# GitHub
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{"website": "github.com", "analysis_type": "combined"}'
```

### E-commerce
```bash
# Shopify
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{"website": "shopify.com", "analysis_type": "combined"}'
```

## Error Handling

### Invalid Website
```bash
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{
    "website": "invalid-domain-that-does-not-exist.com",
    "analysis_type": "combined"
  }'
```

### Missing Website Parameter
```bash
curl -X POST http://localhost:5000/no_auth_analyze \
  -H "Content-Type: application/json" \
  -d '{
    "analysis_type": "combined"
  }'
```

## Python Requests Example

```python
import requests

url = "http://localhost:5000/no_auth_analyze"
payload = {
    "website": "notion.so",
    "analysis_type": "combined",
    "force_refresh": False
}
headers = {
    "Content-Type": "application/json"
}

response = requests.post(url, json=payload, headers=headers)
print(response.json())
```

## JavaScript Fetch Example

```javascript
const response = await fetch('http://localhost:5000/no_auth_analyze', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    website: 'notion.so',
    analysis_type: 'combined',
    force_refresh: false
  })
});

const data = await response.json();
console.log(data);
```

## Notes

- This endpoint is intended for testing and development purposes
- It bypasses all authentication and token validation
- Data is still saved to the database and cached for future requests
- The `no_auth: true` flag in the response indicates this endpoint was used
- All analysis types (ai, apify, combined) work exactly the same as the regular endpoint
