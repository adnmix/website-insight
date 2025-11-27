# Affiliate API Documentation

## Create Affiliate
**Endpoint:** `POST /admin/affiliates`  
**Auth:** Bearer Token (Admin Required)

### Request
```json
{
  "name": "string",           // Required: Affiliate name
  "email": "string",          // Required: Contact email (unique)
  "referral_code": "string",  // Required: Unique referral code
  "platform": "string",       // Optional: youtube, tiktok, instagram
  "platform_username": "string", // Optional: @Username
  "profile_url": "string"     // Optional: https://platform.com/@username
}
```

**Note:** The `commission_rate` field is not currently supported in this simple affiliate system.

### Success Response (200)
```json
{
  "success": true,
  "affiliate": {
    "id": 1,
    "name": "TechGuru",
    "email": "guru@tech.com",
    "referral_code": "TECHGURU123",
    "platform": "youtube",
    "platform_username": "@TechGuru",
    "profile_url": "https://youtube.com/@TechGuru",
    "is_active": true,
    "created_at": "2024-09-16T10:30:00"
  },
  "message": "Affiliate created successfully"
}
```

### Error Responses
- `400`: Missing required field: {field}
- `400`: Referral code already exists
- `400`: Email already registered
- `500`: Failed to create affiliate

## Create Sample Affiliates
**Endpoint:** `POST /admin/create-sample-affiliates`  
**Auth:** Bearer Token (Admin Required)

Creates 3 sample affiliates for testing.

### Request
```json
{}
```

### Response
```json
{
  "success": true,
  "message": "Created 3 affiliates, skipped 0 existing ones",
  "created": ["TECHGURU123", "SAASINSIDER456", "CODEMASTER789"],
  "skipped": [],
  "sample_links": [
    "http://localhost:5000/auth/register?ref=TECHGURU123&utm_source=youtube",
    "http://localhost:5000/auth/register?ref=SAASINSIDER456&utm_source=tiktok",
    "http://localhost:5000/auth/register?ref=CODEMASTER789&utm_source=youtube"
  ]
}
```

## List Affiliates
**Endpoint:** `GET /admin/affiliates`  
**Auth:** Bearer Token (Admin Required)

### Response
```json
{
  "success": true,
  "affiliates": [
    {
      "id": 1,
      "name": "TechGuru",
      "email": "guru@tech.com",
      "referral_code": "TECHGURU123",
      "platform": "youtube",
      "platform_username": "@TechGuru",
      "profile_url": "https://youtube.com/@TechGuru",
      "is_active": true,
      "created_at": "2024-09-16T10:30:00"
    }
  ]
}
```

## Update Affiliate
**Endpoint:** `PUT /admin/affiliates/{id}`  
**Auth:** Bearer Token (Admin Required)

### Request
```json
{
  "name": "Updated Name",     // Optional
  "email": "new@email.com",   // Optional, must be unique
  "platform": "instagram",    // Optional
  "platform_username": "@NewUsername", // Optional
  "profile_url": "https://...", // Optional
  "is_active": false          // Optional
}
```

## Get Affiliate Users
**Endpoint:** `GET /admin/affiliates/{id}/users`  
**Auth:** Bearer Token (Admin Required)

### Response
```json
{
  "success": true,
  "affiliate": {
    "id": 1,
    "name": "TechGuru",
    "email": "guru@tech.com",
    "referral_code": "TECHGURU123",
    "platform": "youtube",
    "platform_username": "@TechGuru",
    "profile_url": "https://youtube.com/@TechGuru",
    "is_active": true,
    "created_at": "2024-09-16T10:30:00"
  },
  "total_users": 5,
  "users": [
    {
      "id": 123,
      "username": "user1",
      "email": "user1@test.com",
      "affiliate_id": 1,
      "utm_source": "youtube",
      "utm_medium": null,
      "utm_campaign": null,
      "utm_content": null,
      "referral_code": "TECHGURU123",
      "is_active": true,
      "created_at": "2024-09-16T11:00:00"
    }
  ]
}
```

## Frontend Implementation Example

```javascript
// Create affiliate
const createAffiliate = async (data) => {
  const response = await fetch('/admin/affiliates', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${localStorage.getItem('adminToken')}`
    },
    body: JSON.stringify({
      name: data.name,
      email: data.email,
      referral_code: data.referralCode,
      platform: data.platform,
      platform_username: data.platformUsername,
      profile_url: data.profileUrl
    })
  });

  const result = await response.json();
  return result;
};

// Generate affiliate link
const generateAffiliateLink = (referralCode, platform) => {
  return `https://app.zeltadata.com/auth/register?ref=${referralCode}&utm_source=${platform}`;
};
```

## Validation Rules
- **Name:** Required, non-empty string
- **Email:** Required, valid email format, unique
- **Referral Code:** Required, unique, typically 3-20 uppercase alphanumeric
- **Platform:** Optional, common values: youtube, tiktok, instagram, twitter
- **Platform Username:** Optional, typically starts with @
- **Profile URL:** Optional, valid URL

## Error Handling
```javascript
if (response.ok) {
  const result = await response.json();
  if (result.success) {
    // Success - affiliate created
    console.log('Created:', result.affiliate);
  } else {
    // API error
    console.error('Error:', result.error);
  }
} else {
  // HTTP error
  console.error('HTTP Error:', response.status);
}
```

## Affiliate Link Format
```
https://app.zeltadata.com/auth/register?ref=TECHGURU123&utm_source=youtube
```

This automatically:
1. Captures UTM parameters
2. Links user to affiliate TECHGURU123
3. Stores affiliate attribution data
