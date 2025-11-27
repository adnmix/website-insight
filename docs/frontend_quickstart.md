# GPT Pricing Fetch - Frontend Quick Start

## 🎯 **What Frontend Should Do**

### **1. Send Request**
```javascript
const response = await fetch('/gpt_pricing_fetch', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${YOUR_AUTH_TOKEN}`
  },
  body: JSON.stringify({
    "website": "example.com"  // Required: website URL
  })
});

const result = await response.json();
```

### **2. Expect Immediate Response**
```javascript
// ✅ SUCCESS (HTTP 200)
{
  "task_id": "uuid-here",
  "status": "queued",
  "message": "GPT pricing fetch started",
  "website": "https://example.com"
}

// ❌ ERROR (HTTP 400/401/500)
{
  "error": "Website parameter is required"
}
```

### **3. Poll Every 10 Seconds**
```javascript
// Start polling immediately after getting task_id
const pollTimer = setInterval(async () => {
  const statusResponse = await fetch(`/gpt_pricing_fetch/${result.task_id}`, {
    headers: {
      'Authorization': `Bearer ${YOUR_AUTH_TOKEN}`
    }
  });

  const status = await statusResponse.json();
  console.log('Status:', status.status); // queued → processing → completed/failed
}, 10000); // 10 seconds
```

### **4. Handle Final Results**
```javascript
// Check status in each poll
if (status.status === 'completed') {
  clearInterval(pollTimer);
  // ✅ SUCCESS: Use pricing data
  console.log('Pricing data:', status.pricing_data);
  // status.pricing_data contains array of pricing plans
}

if (status.status === 'failed') {
  clearInterval(pollTimer);
  // ❌ FAILURE: Show error
  console.error('Error:', status.error);
}
```

## 📋 **Complete Flow Example**

```javascript
async function getPricingPlans(website) {
  try {
    // Step 1: Start task
    const startResponse = await fetch('/gpt_pricing_fetch', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${YOUR_AUTH_TOKEN}`
      },
      body: JSON.stringify({ website })
    });

    if (!startResponse.ok) throw new Error('Failed to start task');

    const taskData = await startResponse.json();
    const taskId = taskData.task_id;

    // Step 2: Poll every 10 seconds for up to 10 minutes
    return new Promise((resolve, reject) => {
      let polls = 0;
      const maxPolls = 60; // 10 minutes

      const timer = setInterval(async () => {
        polls++;

        try {
          const statusResponse = await fetch(`/gpt_pricing_fetch/${taskId}`, {
            headers: { 'Authorization': `Bearer ${YOUR_AUTH_TOKEN}` }
          });

          const status = await statusResponse.json();

          if (status.status === 'completed') {
            clearInterval(timer);
            resolve(status.pricing_data);
          } else if (status.status === 'failed') {
            clearInterval(timer);
            reject(new Error(status.error));
          } else if (polls >= maxPolls) {
            clearInterval(timer);
            reject(new Error('Timeout - try again'));
          }
        } catch (error) {
          clearInterval(timer);
          reject(error);
        }
      }, 10000); // Poll every 10 seconds
    });

  } catch (error) {
    console.error('Pricing fetch failed:', error);
    throw error;
  }
}
```

## 🎯 **Key Points**

### **📤 Send:**
- **Method**: POST
- **Endpoint**: `/gpt_pricing_fetch`
- **Body**: `{"website": "example.com"}`
- **Headers**: Content-Type + Authorization

### **📥 Expect:**
- **Immediate**: `{task_id, status: "queued", message, website}`
- **During polling**: `{task_id, status, website, created_at}`
- **Final success**: `{task_id, status: "completed", pricing_data: [...]}`
- **Final failure**: `{task_id, status: "failed", error: "message"}`

### **🔄 Poll:**
- **When**: Immediately after getting task_id
- **How often**: Every 10 seconds
- **How long**: Maximum 10 minutes (60 polls)
- **Endpoint**: `/gpt_pricing_fetch/{task_id}`

### **✅ Stop When:**
- `status === "completed"` → Use `pricing_data`
- `status === "failed"` → Show `error`
- `polls >= 60` → Timeout error
- Network/auth errors → Stop and handle

## 📊 **Pricing Data Format**
```javascript
[
  {
    "plan_name": "Basic Plan",
    "price": 19,
    "currency": "$",
    "billing_period": "monthly",
    "features": ["Feature 1", "Feature 2"]
  }
]
```

## ⚡ **Quick Test**
```bash
# 1. Start task
curl -X POST http://your-api/gpt_pricing_fetch \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"website": "example.com"}'

# 2. Poll (replace TASK_ID)
curl http://your-api/gpt_pricing_fetch/TASK_ID \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**That's it! Simple 4-step process with 10-second polling.** 🚀


