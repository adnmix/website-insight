# Frontend Affiliate System Guide

## Overview
The affiliate system tracks user attribution through UTM parameters and referral codes. Frontend captures data and passes it to backend during registration.

## Data Sources (Priority Order)

### 1. URL Parameters (Highest Priority)
**Location:** `window.location.search`
```javascript
const urlParams = new URLSearchParams(window.location.search);
const affiliateData = {
  utm_source: urlParams.get('utm_source'),
  utm_medium: urlParams.get('utm_medium'),
  utm_campaign: urlParams.get('utm_campaign'),
  utm_content: urlParams.get('utm_content'),
  ref: urlParams.get('ref')
};
```

### 2. Session Storage
**Location:** `sessionStorage.getItem('affiliateData')`
```javascript
const storedData = sessionStorage.getItem('affiliateData');
if (storedData) {
  const affiliateData = JSON.parse(storedData);
}
```

### 3. Cookies (Fallback)
**Location:** `document.cookie`
```javascript
function getAffiliateCookie() {
  const cookies = document.cookie.split(';');
  for (let cookie of cookies) {
    const [name, value] = cookie.trim().split('=');
    if (name === 'affiliate_data') {
      return JSON.parse(decodeURIComponent(value));
    }
  }
  return null;
}
```

## Implementation Steps

### 1. Capture Affiliate Data on Page Load
```javascript
function captureAffiliateData() {
  // 1. Check URL parameters first
  let affiliateData = getUrlParams();

  // 2. If no URL data, check sessionStorage
  if (!affiliateData.ref && !affiliateData.utm_source) {
    affiliateData = JSON.parse(sessionStorage.getItem('affiliateData') || 'null');
  }

  // 3. If still no data, check cookies
  if (!affiliateData) {
    affiliateData = getAffiliateCookie();
  }

  // Store for later use
  if (affiliateData) {
    sessionStorage.setItem('affiliateData', JSON.stringify(affiliateData));
  }

  return affiliateData;
}
```

### 2. Handle CTA Button Clicks
```javascript
function handleCTAClick() {
  const affiliateData = captureAffiliateData();

  // Build registration URL with affiliate parameters
  let registrationUrl = '/auth/register';
  if (affiliateData) {
    const params = new URLSearchParams();
    Object.entries(affiliateData).forEach(([key, value]) => {
      if (value && !['timestamp', 'landing_page'].includes(key)) {
        params.set(key, value);
      }
    });
    if (params.toString()) {
      registrationUrl += '?' + params.toString();
    }
  }

  // Redirect to registration
  window.location.href = registrationUrl;
}
```

### 3. Registration Form Integration
```javascript
async function registerUser(userData) {
  const affiliateData = captureAffiliateData();

  // Build registration URL
  let registrationUrl = '/auth/register';
  if (affiliateData) {
    const params = new URLSearchParams();
    Object.entries(affiliateData).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    registrationUrl += '?' + params.toString();
  }

  const response = await fetch(registrationUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(userData)
  });

  const result = await response.json();

  if (response.ok) {
    // Clear affiliate data after successful registration
    sessionStorage.removeItem('affiliateData');
    document.cookie = 'affiliate_data=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/';
  }

  return result;
}
```

## Google OAuth Integration
```javascript
function handleGoogleOAuth() {
  const affiliateData = captureAffiliateData();

  let oauthUrl = '/auth/google/login';
  if (affiliateData) {
    const params = new URLSearchParams();
    Object.entries(affiliateData).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    oauthUrl += '?' + params.toString();
  }

  window.location.href = oauthUrl;
}
```

## Expected Backend Responses

### Successful Registration
```json
{
  "success": true,
  "message": "User registered successfully",
  "user": {
    "id": 123,
    "username": "testuser",
    "email": "test@example.com",
    "affiliate_id": 1,
    "utm_source": "instagram",
    "referral_code": "TECHGURU"
  }
}
```

### Affiliate Linked
When affiliate is found and linked:
```json
{
  "success": true,
  "message": "User registered successfully",
  "user": {
    "affiliate_id": 1,
    "referral_code": "TECHGURU"
  }
}
```

### No Affiliate Found
When no affiliate is linked:
```json
{
  "success": true,
  "message": "User registered successfully",
  "user": {
    "affiliate_id": null,
    "utm_source": "instagram"
  }
}
```

## Error Handling

### Invalid Referral Code
```json
{
  "error": "Registration failed",
  "message": "Invalid referral code"
}
```

### Duplicate Email
```json
{
  "error": "Registration failed",
  "message": "Email already registered"
}
```

## Testing URLs

### With Referral Code
```
http://localhost:5000/auth/register?ref=TECHGURU&utm_source=instagram
```

### With Full UTM
```
http://localhost:5000/auth/register?utm_source=instagram&utm_medium=social&utm_campaign=affiliate&ref=TECHGURU
```

### No Affiliate Data
```
http://localhost:5000/auth/register
```

## Key Points

1. **Always capture data on page load** and store in sessionStorage
2. **Check URL parameters first**, then sessionStorage, then cookies
3. **Include affiliate data in registration requests** as URL parameters
4. **Clear affiliate data after successful registration**
5. **Handle both referral codes and UTM parameters**
6. **Support Google OAuth with affiliate parameters**

## Storage Strategy

- **sessionStorage**: Primary storage, survives page refreshes
- **Cookies**: Backup storage, survives browser sessions (30 days)
- **URL Parameters**: Initial capture point

This ensures affiliate attribution works even if users:
- Refresh the page
- Close and reopen browser
- Come back days later
