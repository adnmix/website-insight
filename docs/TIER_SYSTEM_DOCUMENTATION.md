# Tier System Documentation

## Overview

The application has been updated from a token-based system to a subscription tier system with the following tiers:

- **Starter**: $27/month or $228/year (30 Lovable Prompts)
- **Business**: $69/month or €540/year (100 Lovable Prompts)  
- **Enterprise**: €119/month or €1,044/year (Unlimited Lovable Prompts)

## Database Changes

### New User Model Fields

```python
# Subscription tier system fields
subscription_tier = db.Column(db.String(50), default='none')  # 'none', 'starter', 'business', 'enterprise'
subscription_interval = db.Column(db.String(20), default='monthly')  # 'monthly', 'annually'
lovable_prompts_remaining = db.Column(db.Integer, default=0)  # Lovable prompts remaining
lovable_prompts_used = db.Column(db.Integer, default=0)  # Total lovable prompts used

# Legacy token fields (for backward compatibility)
tokens_remaining = db.Column(db.Integer, default=0)
tokens_used = db.Column(db.Integer, default=0)
tokens_purchased = db.Column(db.Integer, default=0)
```

### Tier Limits

| Tier | Lovable Prompts | Searches | Users |
|------|----------------|----------|-------|
| Starter | 30 | Unlimited | 1 |
| Business | 100 | Unlimited | 2 |
| Enterprise | Unlimited | Unlimited | 4 |

## API Endpoints

### 1. Get Stripe Configuration
```
GET /stripe/config
```

**Response:**
```json
{
  "publishableKey": "pk_test_...",
  "plans": {
    "starter": {
      "monthly": {"priceId": "price_1S0mgTHEywa2v3XiHVJluCkd", "price": 27, "currency": "usd"},
      "annually": {"priceId": "price_1S0nBXHEywa2v3XiU9DWm5go", "price": 228, "currency": "usd", "savings": 96}
    },
    "business": {
      "monthly": {"priceId": "price_1S0mheHEywa2v3XizLRqGXse", "price": 69, "currency": "usd"},
      "annually": {"priceId": "price_1S0nDAHEywa2v3XiBX5nX9DO", "price": 540, "currency": "eur", "savings": 312}
    },
    "enterprise": {
      "monthly": {"priceId": "price_1S0nAzHEywa2v3XijTr4rz2W", "price": 119, "currency": "eur"},
      "annually": {"priceId": "price_1S0nE8HEywa2v3XiWCBk7lkw", "price": 1044, "currency": "eur", "savings": 384}
    }
  }
}
```

### 2. Create Subscription
```
POST /stripe/create-subscription
```

**Request Body:**
```json
{
  "user_id": 123,
  "tier": "starter",  // "starter", "business", "enterprise"
  "interval": "monthly"  // "monthly", "annually"
}
```

**Response:**
```json
{
  "sessionId": "cs_test_...",
  "url": "https://checkout.stripe.com/..."
}
```

### 3. Use Lovable Prompt
```
POST /lovable-prompts/use
```

**Request Body:**
```json
{
  "user_id": 123,
  "prompt_text": "Analyze this website's SEO performance"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Lovable prompt used successfully",
  "lovable_prompts_remaining": 29,
  "lovable_prompts_used": 1
}
```

### 4. Get Lovable Prompt Status
```
GET /lovable-prompts/status?user_id=123
```

**Response:**
```json
{
  "subscription_tier": "starter",
  "subscription_status": "active",
  "lovable_prompts_remaining": 29,
  "lovable_prompts_used": 1,
  "tier_limits": {
    "lovable_prompts": 30,
    "searches": "unlimited",
    "users": 1
  },
  "can_use_lovable_prompt": true
}
```

## User Model Methods

### `can_search()`
Check if user can perform searches based on subscription tier.

**Returns:** `(bool, str)` - (can_search, message)

### `can_use_lovable_prompt()`
Check if user can use a lovable prompt based on tier limits.

**Returns:** `(bool, str)` - (can_use, message)

### `get_tier_limits()`
Get the limits for the user's current tier.

**Returns:** `dict` - Tier limits

## Migration

### Running the Migration

1. **Database Migration**: First, add the new columns to your database:
   ```sql
   ALTER TABLE users ADD COLUMN subscription_tier VARCHAR(50) DEFAULT 'none';
   ALTER TABLE users ADD COLUMN subscription_interval VARCHAR(20) DEFAULT 'monthly';
   ALTER TABLE users ADD COLUMN lovable_prompts_remaining INTEGER DEFAULT 0;
   ALTER TABLE users ADD COLUMN lovable_prompts_used INTEGER DEFAULT 0;
   ```

2. **Data Migration**: Run the migration script:
   ```bash
   python migrate_tier_system.py
   ```

### Migration Script Features

- Sets default values for new fields
- Assigns lovable prompts to users with active subscriptions
- Provides summary of user tier distribution
- Handles existing users gracefully

## Stripe Webhook Updates

The webhook handlers have been updated to:

1. **Extract tier information** from subscription metadata
2. **Set lovable prompts** based on tier limits
3. **Update user tier** and interval information
4. **Handle subscription lifecycle** events

## Frontend Integration

### 1. Pricing Page
Display the 6 subscription options with monthly/annual toggle:

```javascript
// Fetch available plans
const response = await fetch('/stripe/config');
const { plans } = await response.json();

// Display plans
Object.entries(plans).forEach(([tier, intervals]) => {
  console.log(`${tier}: ${intervals.monthly.price}${intervals.monthly.currency}/month`);
});
```

### 2. Subscription Creation
```javascript
const response = await fetch('/stripe/create-subscription', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    user_id: userId,
    tier: 'starter',
    interval: 'monthly'
  })
});

const { url } = await response.json();
window.location.href = url;
```

### 3. Lovable Prompts
```javascript
// Check if user can use lovable prompt
const statusResponse = await fetch(`/lovable-prompts/status?user_id=${userId}`);
const status = await statusResponse.json();

if (status.can_use_lovable_prompt) {
  // Use lovable prompt
  const useResponse = await fetch('/lovable-prompts/use', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: userId,
      prompt_text: "Custom prompt text"
    })
  });
}
```

## Backward Compatibility

The system maintains backward compatibility with the token system:

- **Legacy token fields** are preserved
- **Existing token-based searches** continue to work
- **Gradual migration** from tokens to tiers is supported

## Testing

### Test Subscription Creation
```bash
curl -X POST http://localhost:5000/stripe/create-subscription \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1, "tier": "starter", "interval": "monthly"}'
```

### Test Lovable Prompts
```bash
curl -X POST http://localhost:5000/lovable-prompts/use \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1, "prompt_text": "Test prompt"}'
```

## Security Considerations

1. **User ID validation** on all endpoints
2. **Subscription status checks** before allowing features
3. **Tier limit enforcement** for lovable prompts
4. **Stripe webhook signature verification**

## Monitoring

Key metrics to monitor:

- **Subscription conversion rates** by tier
- **Lovable prompt usage** patterns
- **User tier distribution**
- **Subscription churn rates**
- **Payment success/failure rates**
