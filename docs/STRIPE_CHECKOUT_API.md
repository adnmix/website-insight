# Stripe Checkout API Documentation

## 🔗 **Create Subscription Endpoint**

### **Endpoint:**
```
POST /stripe/create-subscription
```

### **Request Body:**
```json
{
  "user_id": 123,
  "tier": "starter",        // "starter", "business", "enterprise"
  "interval": "monthly"     // "monthly", "annually"
}
```

### **Response:**
```json
{
  "sessionId": "cs_test_...",
  "url": "https://checkout.stripe.com/pay/cs_test_..."
}
```

## 🚀 **Frontend Implementation**

### **Subscribe Function:**
```javascript
const handleSubscribe = async (tier, interval) => {
  try {
    const response = await fetch('/stripe/create-subscription', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: currentUser.id,
        tier: tier,        // 'starter', 'business', 'enterprise'
        interval: interval // 'monthly', 'annually'
      })
    });

    const { url } = await response.json();
    
    // Redirect to Stripe checkout
    window.location.href = url;
    
  } catch (error) {
    console.error('Error creating subscription:', error);
  }
};
```

### **Usage Example:**
```javascript
// Subscribe to Starter Monthly
handleSubscribe('starter', 'monthly');

// Subscribe to Business Annual
handleSubscribe('business', 'annually');
```

## 📊 **Available Plans**

| Tier | Monthly | Annually | Lovable Prompts |
|------|---------|----------|-----------------|
| **Starter** | $27 | $228 | 30 |
| **Business** | $69 | €540 | 100 |
| **Enterprise** | €119 | €1,044 | Unlimited |

## 🔄 **Success/Cancel URLs**

### **Current Redirect URLs:**
- **Success**: `https://website-insight-analyzer.vercel.app/subscription-success?session_id={CHECKOUT_SESSION_ID}`
- **Cancel**: `https://website-insight-analyzer.vercel.app/subscription-cancel`

### **Frontend Pages to Create:**
- `/subscription-success` - Handle successful payment
- `/subscription-cancel` - Handle cancelled payment

## ✅ **What Backend Handles**

- ✅ **Stripe Price ID mapping** (tier + interval → price_id)
- ✅ **Customer creation** (if needed)
- ✅ **Checkout session creation**
- ✅ **Metadata storage** (user_id, tier, interval)
- ✅ **Webhook processing** (updates user subscription)

## ❌ **What Frontend Handles**

- ❌ **User authentication** (send user_id)
- ❌ **Plan selection** (send tier + interval)
- ❌ **Redirect to Stripe** (use returned URL)
- ❌ **Success/Cancel pages** (handle redirects)

## 🎯 **Complete Flow**

1. **User selects plan** → Frontend calls `/stripe/create-subscription`
2. **Backend creates session** → Returns Stripe checkout URL
3. **Frontend redirects** → `window.location.href = url`
4. **User pays on Stripe** → Completes payment
5. **Stripe redirects** → Success/Cancel page
6. **Webhook updates user** → Subscription active

## 🔧 **Error Handling**

```javascript
const handleSubscribe = async (tier, interval) => {
  try {
    const response = await fetch('/stripe/create-subscription', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: currentUser.id,
        tier: tier,
        interval: interval
      })
    });

    if (!response.ok) {
      throw new Error('Failed to create subscription');
    }

    const { url } = await response.json();
    window.location.href = url;
    
  } catch (error) {
    console.error('Error:', error);
    alert('Failed to create subscription. Please try again.');
  }
};
```

## 📋 **Testing**

### **Test Request:**
```bash
curl -X POST http://localhost:5000/stripe/create-subscription \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1, "tier": "starter", "interval": "monthly"}'
```

### **Expected Response:**
```json
{
  "sessionId": "cs_test_...",
  "url": "https://checkout.stripe.com/..."
}
```

## 🎉 **Ready to Implement!**

- ✅ Backend endpoint ready
- ✅ Stripe integration configured
- ✅ Price IDs mapped
- ✅ Webhook handlers active

**Just implement the frontend subscribe function and redirect logic!**
