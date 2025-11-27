# Lovable Endpoints Documentation

## Overview

The Lovable endpoints provide functionality for generating AI-powered app creation prompts based on SaaS analysis data. These endpoints integrate with the tier system to manage user access and usage limits.

## Endpoints

### 1. Generate Lovable Prompt

**Endpoint:** `POST /generate-lovable-prompt`

**Description:** Generates a detailed Lovable app creation prompt from SaaS analysis data. The prompt is designed to be used with Lovable's AI app builder to create functional SaaS applications.

**Authentication:** Optional (with tier-based usage limits)

**Request Body:**
```json
{
  "saas_data": {
    // Complete SaaS analysis data including:
    // - categories
    // - description
    // - features
    // - pricing_data
    // - financials
    // - traffic information
  },
  "company_id": 123,
  "force_refresh": false
}
```

**Alternative using domain:**
```json
{
  "saas_data": {
    // Complete SaaS analysis data
  },
  "domain": "cloudinary.com",
  "force_refresh": false
}
```

**Parameters:**
- `saas_data` (required): Complete SaaS analysis data in JSON format
- `company_id` (required): **Integer ID** of the company from the database (not the domain)
- `force_refresh` (optional): Force regeneration even if cached (default: false)

**Important:** The `company_id` must be the integer primary key from the `saas_companies` table, not the domain string. You can get this ID from the `/api/companies` endpoint response.

**Alternative:** You can also use `domain` instead of `company_id` to identify the company by its domain name.

**Response:**
```json
{
  "success": true,
  "lovable_prompt": "Build me a SaaS app that...",
  "model": "gpt-5-mini",
  "cached": false,
  "company_id": "string",
  "created_at": "2024-01-01T00:00:00Z"
}
```

**Error Responses:**
- `400`: Missing required parameters
- `403`: User cannot use lovable prompt (insufficient credits/tier)
- `404`: Company not found
- `500`: Internal server error

**Features:**
- **Caching**: Prompts are cached per company to avoid regeneration
- **Tier Management**: Respects user subscription tier limits
- **Usage Tracking**: Tracks usage per user and company
- **Data Truncation**: Automatically truncates large SaaS data to prevent timeouts
- **Enterprise Unlimited**: Enterprise users have unlimited lovable prompts

**Usage Limits by Tier:**
- **Starter**: 30 lovable prompts
- **Business**: 100 lovable prompts  
- **Enterprise**: Unlimited lovable prompts

### 2. Use Lovable Prompt

**Endpoint:** `POST /lovable-prompts/use`

**Description:** Manually decrements a user's lovable prompt count. Used for tracking when prompts are consumed outside the main generation endpoint.

**Authentication:** Required

**Request Body:**
```json
{
  "user_id": "string",
  "prompt_text": "string"
}
```

**Parameters:**
- `user_id` (required): ID of the user
- `prompt_text` (required): The prompt text being used

**Response:**
```json
{
  "success": true,
  "message": "Lovable prompt used successfully",
  "lovable_prompts_remaining": 29,
  "lovable_prompts_used": 1
}
```

**Error Responses:**
- `400`: Missing required parameters
- `403`: User cannot use lovable prompt
- `404`: User not found
- `500`: Internal server error

### 3. Get Lovable Prompt Status

**Endpoint:** `GET /lovable-prompts/status`

**Description:** Retrieves the current lovable prompt status for a user, including remaining prompts, usage, and tier information.

**Authentication:** Required

**Query Parameters:**
- `user_id` (required): ID of the user

**Response:**
```json
{
  "subscription_tier": "business",
  "subscription_status": "active",
  "lovable_prompts_remaining": 95,
  "lovable_prompts_used": 5,
  "tier_limits": {
    "lovable_prompts": 100,
    "searches": "unlimited",
    "users": 2
  },
  "can_use_lovable_prompt": true
}
```

**Error Responses:**
- `400`: Missing user_id parameter
- `404`: User not found
- `500`: Internal server error

## Prompt Generation Logic

### System Prompt
The endpoint uses a sophisticated system prompt that instructs the AI to:

1. **Analyze SaaS Data**: Read and understand the provided JSON data
2. **Generate Directive Prompt**: Create a prompt in "Build me a SaaS app that..." format
3. **Include Key Elements**:
   - Company summary (1-2 sentences)
   - Core features
   - Pricing tiers with plans and features
   - Target audience
   - Unique value proposition
   - Tech stack (React + Next.js, Node.js/Express, PostgreSQL, TailwindCSS, Stripe, AWS)
   - Best practices (optimized, scalable, secure)
   - Authentication and role-based access
   - Modern UI requirements

4. **Output Format**: Only the prompt text, no explanations or JSON

### Example Generated Prompt
```
Build me a SaaS app that helps small businesses manage their customer relationships and sales pipeline. The app should include contact management, lead tracking, deal pipeline visualization, email integration, and reporting dashboards. 

Pricing tiers:
- Starter ($29/month): Up to 1,000 contacts, basic reporting, email integration
- Professional ($79/month): Up to 10,000 contacts, advanced analytics, API access, team collaboration
- Enterprise ($199/month): Unlimited contacts, custom integrations, dedicated support, white-label options

Target audience: Small to medium businesses, sales teams, and entrepreneurs who need a comprehensive CRM solution.

Unique value proposition: Simple yet powerful CRM with intuitive interface and affordable pricing for growing businesses.

Tech stack: React + Next.js frontend, Node.js/Express backend, PostgreSQL database, TailwindCSS for styling, Stripe for payments, AWS hosting. Include OAuth authentication, role-based access control, and REST API for integrations.

Make the UI clean and modern SaaS-style with dashboards, pricing page, and onboarding flow.
```

## Database Schema

### User Model Fields
- `lovable_prompts_remaining`: Number of prompts remaining
- `lovable_prompts_used`: Number of prompts used
- `subscription_tier`: User's subscription tier
- `subscription_status`: Active/inactive subscription status

### SaasCompany Model Fields
- `lovable_prompt`: Generated prompt text
- `lovable_prompt_cached`: Whether prompt is cached
- `lovable_prompt_created_at`: Timestamp of prompt creation

### UserTokenUsage Model
Tracks usage per user, domain, and analysis type to prevent duplicate charges.

## Integration with Tier System

The lovable endpoints integrate with the subscription tier system:

1. **Starter Tier**: 30 lovable prompts
2. **Business Tier**: 100 lovable prompts
3. **Enterprise Tier**: Unlimited lovable prompts

Users must have an active subscription to use lovable prompts. The system automatically checks tier limits and decrements remaining prompts on each use.

## Error Handling

The endpoints include comprehensive error handling for:
- Missing or invalid parameters
- User authentication and authorization
- Database errors
- API rate limiting
- Data validation

## Caching Strategy

- Prompts are cached per company to avoid regeneration
- Cache can be bypassed with `force_refresh=true`
- Cached prompts include creation timestamp
- Cache is stored in the database for persistence

## Common Frontend Mistakes

### 1. Using Domain Instead of Company ID
**Error:** `invalid input syntax for type integer: "cloudinary.com"`

**Problem:** Frontend sends domain string as `company_id` instead of integer ID.

**Incorrect:**
```json
{
  "company_id": "cloudinary.com",
  "saas_data": {...}
}
```

**Correct:**
```json
{
  "company_id": 123,
  "saas_data": {...}
}
```

**Solution:** Get the company ID from the `/api/companies` endpoint response, which includes the `id` field for each company.

### 2. Missing Required Parameters
**Error:** `Missing saas_data in request body` or `Missing company_id in request body`

**Solution:** Ensure both `saas_data` and `company_id` are included in the request body.

### 3. Invalid Company ID
**Error:** `Company not found`

**Solution:** Verify the company ID exists by checking the `/api/companies` endpoint first.

## Security Considerations

- Authentication required for usage tracking
- Tier-based access control
- Input validation and sanitization
- Rate limiting through usage tracking
- Secure database operations with proper error handling
