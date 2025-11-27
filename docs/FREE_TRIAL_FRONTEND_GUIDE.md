# 🎯 Free Trial API Frontend Integration Guide

This document provides complete frontend integration instructions for the 3-day free trial system with automatic Stripe billing.

## 📋 API Endpoints Overview

| Endpoint | Method | Purpose | Authentication |
|----------|--------|---------|----------------|
| `/trial/start` | POST | Start free trial with payment setup | User session |
| `/trial/status` | GET | Get user's trial status | User session |
| `/trial/convert` | POST | Convert trial to paid subscription | User session |
| `/trial/cancel` | POST | Cancel active free trial | User session |
| `/stripe/create-subscription` | POST | Create paid subscription | User session |

---

## 🚀 1. Starting a Free Trial

### Endpoint: `POST /trial/start`

**Purpose:** Initiates a 3-day free trial and collects payment information for automatic billing.

### Request Format
```javascript
const response = await fetch('/trial/start', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${userSessionToken}`
  },
  body: JSON.stringify({
    user_id: 123,           // Required: User ID
    tier: "business",       // Required: "starter" | "business" | "enterprise"
    interval: "monthly"     // Required: "monthly" | "annually"
  })
});
```

### Request Parameters
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | number | ✅ | User's database ID |
| `tier` | string | ✅ | Subscription tier to trial |
| `interval` | string | ✅ | Billing interval |

### Success Response (200)
```javascript
{
  "success": true,
  "message": "Starting business trial with automatic billing setup",
  "checkout_url": "https://checkout.stripe.com/pay/cs_test_...",
  "session_id": "cs_test_...",
  "trial_info": {
    "tier": "business",
    "interval": "monthly",
    "trial_days": 3,
    "will_auto_charge": true
  }
}
```

### Error Responses

#### 400 Bad Request - Validation Error
```javascript
{
  "error": "Invalid tier"
}
```

#### 400 Bad Request - Trial Not Available
```javascript
{
  "error": "User already has an active subscription"
}
```

#### 404 Not Found - User Not Found
```javascript
{
  "error": "User not found"
}
```

### Frontend Integration Steps

```javascript
async function startFreeTrial(userId, tier, interval) {
  try {
    const response = await fetch('/trial/start', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${userSessionToken}`
      },
      body: JSON.stringify({
        user_id: userId,
        tier: tier,
        interval: interval
      })
    });

    const data = await response.json();

    if (data.success) {
      // Redirect to Stripe checkout
      window.location.href = data.checkout_url;
    } else {
      // Handle error
      showError(data.error);
    }
  } catch (error) {
    console.error('Trial start failed:', error);
    showError('Failed to start trial');
  }
}
```

---

## 📊 2. Checking Trial Status

### Endpoint: `GET /trial/status`

**Purpose:** Get current trial status and eligibility information.

### Request Format
```javascript
const response = await fetch(`/trial/status?user_id=${userId}`, {
  method: 'GET',
  headers: {
    'Authorization': `Bearer ${userSessionToken}`
  }
});
```

### Query Parameters
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | number | ✅ | User's database ID |

### Success Response (200)
```javascript
{
  "success": true,
  "trial": {
    "status": "active",
    "tier": "business",
    "start_date": "2025-09-18T16:26:36.394727",
    "end_date": "2025-09-21T16:26:36.394727",
    "converted_to_subscription": false,
    "can_search": true,
    "can_use_lovable_prompt": true
  },
  "can_start_trial": false
}
```

### Trial Status Values
| Status | Description | User Access |
|--------|-------------|-------------|
| `"none"` | No trial ever started | No trial access |
| `"active"` | Trial in progress | Full access to trial tier |
| `"expired"` | Trial ended | No access |
| `"converted"` | Trial converted to paid | Full paid access |

### No Active Trial Response
```javascript
{
  "success": true,
  "trial": null,
  "can_start_trial": true
}
```

### Frontend Usage Example

```javascript
async function checkTrialStatus(userId) {
  try {
    const response = await fetch(`/trial/status?user_id=${userId}`, {
      headers: {
        'Authorization': `Bearer ${userSessionToken}`
      }
    });

    const data = await response.json();

    if (data.trial) {
      // User has trial history
      const { status, tier, end_date } = data.trial;

      if (status === 'active') {
        showTrialActive(tier, end_date);
      } else if (status === 'expired') {
        showTrialExpired();
      }
    } else if (data.can_start_trial) {
      // User can start trial
      showStartTrialButton();
    }
  } catch (error) {
    console.error('Status check failed:', error);
  }
}
```

---

## 💰 3. Converting Trial to Paid

### Endpoint: `POST /trial/convert`

**Purpose:** Manually convert an active trial to a paid subscription.

### Request Format
```javascript
const response = await fetch('/trial/convert', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${userSessionToken}`
  },
  body: JSON.stringify({
    user_id: 123,
    tier: "business",
    interval: "monthly"
  })
});
```

### Request Parameters
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | number | ✅ | User's database ID |
| `tier` | string | ✅ | Target subscription tier |
| `interval` | string | ✅ | Billing interval |

### Success Response (200)
```javascript
{
  "success": true,
  "message": "Trial converted to business monthly subscription",
  "subscription": {
    "tier": "business",
    "interval": "monthly",
    "status": "active",
    "trial_converted": true
  }
}
```

### Error Responses

#### 400 Bad Request - No Active Trial
```javascript
{
  "error": "No active trial to convert"
}
```

### Frontend Integration

```javascript
async function convertTrialToPaid(userId, tier, interval) {
  try {
    const response = await fetch('/trial/convert', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${userSessionToken}`
      },
      body: JSON.stringify({
        user_id: userId,
        tier: tier,
        interval: interval
      })
    });

    const data = await response.json();

    if (data.success) {
      showConversionSuccess(data.subscription);
    } else {
      showError(data.error);
    }
  } catch (error) {
    console.error('Conversion failed:', error);
  }
}
```

---

## ❌ 4. Canceling a Free Trial

### Endpoint: `POST /trial/cancel`

**Purpose:** Immediately cancel an active free trial and revoke access.

### Request Format
```javascript
const response = await fetch('/trial/cancel', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${userSessionToken}`
  },
  body: JSON.stringify({
    user_id: 123  // Required: User ID
  })
});
```

### Request Parameters
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | number | ✅ | User's database ID |

### Success Response (200)
```javascript
{
  "success": true,
  "message": "Trial canceled successfully",
  "canceled_at": "2025-09-18T16:30:45.123456",
  "access_revoked": true
}
```

### Error Responses

#### 400 Bad Request - No Active Trial
```javascript
{
  "error": "No active trial to cancel"
}
```

#### 404 Not Found - User Not Found
```javascript
{
  "error": "User not found"
}
```

#### 500 Internal Server Error - Stripe API Failure
```javascript
{
  "error": "Failed to cancel subscription on Stripe"
}
```

#### 500 Internal Server Error - General Failure
```javascript
{
  "error": "Failed to cancel subscription"
}
```

### Important Notes

#### Trial Cancellation Behavior
- ✅ **Smart status checking**: Checks actual Stripe subscription status (not just database)
- ✅ **Deletes trial subscriptions**: Uses `stripe.Subscription.delete()` for trialing subscriptions
- ✅ **Cancels paid subscriptions**: Uses `stripe.Subscription.modify()` for active/past_due subscriptions
- ✅ **Handles already-canceled**: Gracefully handles subscriptions already canceled/deleted in Stripe
- ✅ **No charges**: User won't be charged for canceled trials
- ✅ **Database synchronization**: Updates database status to match Stripe
- ✅ **Graceful error handling**: Handles already-deleted/canceled subscriptions properly
- ✅ **Detailed error messages**: Provides specific error details for debugging

### Frontend Integration

```javascript
async function cancelTrial(userId) {
  try {
    const response = await fetch('/trial/cancel', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${userSessionToken}`
      },
      body: JSON.stringify({
        user_id: userId
      })
    });

    const data = await response.json();

    if (data.success) {
      showCancelSuccess(data);
      // Immediately revoke access
      updateUserAccess(false);
      // Update UI to show trial expired state
      showTrialExpired();
    } else {
      // Handle specific error cases
      switch (data.error) {
        case "No active trial to cancel":
          showError("Your trial is not currently active.");
          break;
        case "Failed to cancel subscription on Stripe":
          showError("Trial canceled locally, but there was an issue with Stripe. Please contact support.");
          break;
        case "Failed to cancel subscription":
          showError("Unable to cancel trial. Please try again or contact support.");
          break;
        default:
          showError(data.error || "Failed to cancel trial");
      }
    }
  } catch (error) {
    console.error('Trial cancel failed:', error);
    if (error.name === 'TypeError') {
      showError('Network error - please check your connection');
    } else {
      showError('Failed to cancel trial - please try again');
    }
  }
}

// Usage in UI
cancelTrialButton.addEventListener('click', async () => {
  const confirmed = confirm('Are you sure you want to cancel your trial? You will lose access immediately.');
  if (confirmed) {
    await cancelTrial(userId);
  }
});
```

---

## 💳 5. Creating Direct Paid Subscription

### Endpoint: `POST /stripe/create-subscription`

**Purpose:** Create a paid subscription without trial (for comparison).

### Request Format
```javascript
const response = await fetch('/stripe/create-subscription', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${userSessionToken}`
  },
  body: JSON.stringify({
    user_id: 123,
    tier: "business",
    interval: "monthly",
    is_trial: false  // Explicitly set to false for paid
  })
});
```

### Request Parameters
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | number | ✅ | User's database ID |
| `tier` | string | ✅ | Subscription tier |
| `interval` | string | ✅ | Billing interval |
| `is_trial` | boolean | ❌ | Set to `false` for paid subscriptions |

### Success Response (200)
```javascript
{
  "sessionId": "cs_test_...",
  "url": "https://checkout.stripe.com/pay/cs_test_...",
  "is_trial": false
}
```

---

## 🔄 Complete User Flow Integration

### Trial Start Flow
```javascript
// 1. User clicks "Start Free Trial"
startTrialButton.addEventListener('click', async () => {
  await startFreeTrial(userId, 'business', 'monthly');
});

// 2. Redirect to Stripe checkout
// User enters payment info on Stripe's secure page

// 3. After successful payment setup:
// - Stripe redirects to success URL
// - Backend processes webhook events
// - Trial becomes active immediately
```

### Trial Monitoring Flow
```javascript
// Check trial status periodically
setInterval(() => {
  checkTrialStatus(userId);
}, 60000); // Every minute

// Or check when user visits relevant pages
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    checkTrialStatus(userId);
  }
});
```

### Trial Conversion Flow
```javascript
// User clicks "Upgrade Now" during trial
convertButton.addEventListener('click', async () => {
  await convertTrialToPaid(userId, 'business', 'monthly');
});
```

### Trial Cancellation Flow
```javascript
// User clicks "Cancel Trial" during trial
cancelButton.addEventListener('click', async () => {
  const confirmed = confirm('Are you sure you want to cancel your trial? You will lose access immediately.');
  if (confirmed) {
    await cancelTrial(userId);
  }
});
```

---

## 🎨 UI States & Messages

### Trial Active State
```javascript
function showTrialActive(tier, endDate) {
  const daysLeft = Math.ceil((new Date(endDate) - new Date()) / (1000 * 60 * 60 * 24));

  trialBanner.innerHTML = `
    <div class="trial-banner success">
      🎯 You're on a ${tier} trial! ${daysLeft} days remaining.
      <button onclick="convertTrial()">Upgrade Now</button>
    </div>
  `;
}
```

### Trial Expired State
```javascript
function showTrialExpired() {
  trialBanner.innerHTML = `
    <div class="trial-banner warning">
      ⏰ Your trial has ended. Upgrade to continue using all features.
      <button onclick="showPricing()">View Plans</button>
    </div>
  `;
}
```

### Trial Canceled State
```javascript
function showTrialCanceled() {
  trialBanner.innerHTML = `
    <div class="trial-banner warning">
      🚫 Your trial has been canceled. You can start a new trial anytime.
      <button onclick="showPricing()">View Plans</button>
    </div>
  `;
}
```

### Trial Available State
```javascript
function showStartTrialButton() {
  trialBanner.innerHTML = `
    <div class="trial-banner info">
      ✨ Start your 3-day free trial of Business plan!
      <button onclick="startTrial('business', 'monthly')">Start Trial</button>
    </div>
  `;
}
```

---

## ⚠️ Error Handling

### Network Errors
```javascript
try {
  const response = await fetch('/trial/start', options);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  const data = await response.json();
  // Handle success
} catch (error) {
  if (error.name === 'TypeError') {
    showError('Network error - please check your connection');
  } else {
    showError('Something went wrong - please try again');
  }
}
```

### Authentication Errors
```javascript
if (response.status === 401) {
  // Redirect to login
  window.location.href = '/login';
}
```

### Validation Errors
```javascript
if (response.status === 400) {
  const error = await response.json();
  showError(error.error);
}
```

---

## 🔧 Environment Setup

### Required Environment Variables
```javascript
// Make sure your frontend knows these endpoints
const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://your-api.com';

// Available tiers
const TIERS = {
  starter: { name: 'Starter', price: 12 },
  business: { name: 'Business', price: 35 },
  enterprise: { name: 'Enterprise', price: 89 }
};
```

---

## 📱 Mobile Considerations

### Progressive Web App (PWA)
- Handle offline scenarios
- Cache trial status locally
- Sync with server when online

### Mobile-Specific UI
```javascript
// Mobile-optimized trial banner
function showMobileTrialBanner(tier, daysLeft) {
  return `
    <div class="mobile-trial-banner">
      <span class="icon">🎯</span>
      <div class="text">
        <strong>${tier} Trial</strong>
        <small>${daysLeft} days left</small>
      </div>
      <button class="upgrade-btn">Upgrade</button>
    </div>
  `;
}
```

---

## 🎯 Best Practices

### 1. User Experience
- ✅ **Clear CTAs**: "Start Free Trial" buttons prominently displayed
- ✅ **Progress Indicators**: Show trial days remaining
- ✅ **Urgency**: Highlight time-limited nature
- ✅ **Value Props**: Explain what's included

### 2. Error Handling
- ✅ **Graceful Degradation**: Show cached data if API fails
- ✅ **Retry Logic**: Auto-retry failed requests
- ✅ **User Feedback**: Clear error messages
- ✅ **Loading States**: Show spinners during API calls

### 3. Performance
- ✅ **Lazy Loading**: Load trial components only when needed
- ✅ **Caching**: Cache trial status to reduce API calls
- ✅ **Optimistic Updates**: Update UI immediately, sync later

### 4. Analytics
- ✅ **Track Events**: Trial starts, conversions, expirations
- ✅ **Conversion Funnels**: Monitor drop-off points
- ✅ **A/B Testing**: Test different trial offers

---

## 🔍 Testing Checklist

### API Integration Tests
- [ ] Trial start with valid data
- [ ] Trial start with invalid tier
- [ ] Trial start for user with active subscription
- [ ] Trial status check for active trial
- [ ] Trial status check for expired trial
- [ ] Trial conversion with valid data
- [ ] Trial conversion without active trial
- [ ] Trial cancellation for active trial
- [ ] Trial cancellation for non-active trial
- [ ] Trial cancellation access revocation

### UI Tests
- [ ] Trial banner displays correctly
- [ ] Trial countdown updates properly
- [ ] Error states handled gracefully
- [ ] Loading states work correctly
- [ ] Mobile responsive design

### Edge Cases
- [ ] Network connectivity issues
- [ ] Browser refresh during trial setup
- [ ] Multiple trial start attempts
- [ ] Session expiration during trial

---

## 📞 Support & Troubleshooting

### Common Issues

#### Issue: Trial doesn't start
```
Solution: Check user authentication and trial eligibility
Debug: Call /trial/status to verify user state
```

#### Issue: Stripe checkout fails
```
Solution: Verify Stripe keys and webhook endpoints
Debug: Check browser console for Stripe errors
```

#### Issue: Trial status not updating
```
Solution: Check webhook delivery and processing
Debug: Monitor server logs for webhook events
```

#### Issue: Trial cancel button doesn't work
```
Solution: Verify user has active trial and check API response
Debug: Call /trial/status to verify trial state
```

### Contact Information
- **API Documentation**: `/api/docs`
- **Webhook Logs**: Server logs
- **Stripe Dashboard**: Payment processing status

---

## 🎉 Conclusion

This free trial system provides:
- ✅ **Seamless User Experience**: 3-day trial with automatic billing setup
- ✅ **Robust Error Handling**: Comprehensive validation and error responses
- ✅ **Real-time Updates**: Live trial status monitoring
- ✅ **Conversion Optimization**: Easy upgrade path during trial
- ✅ **Mobile-Friendly**: Responsive design considerations

The integration is **production-ready** and follows industry best practices for subscription trials with Stripe.
