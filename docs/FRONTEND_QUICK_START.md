# Frontend Quick Start - Tier System

## 🔗 **Lovable Prompts API Endpoints**

### **NEW Endpoints (Ready to Use):**

#### **1. Get Status:**
```
GET /lovable-prompts/status?user_id=123
```
**Response:**
```json
{
  "subscription_tier": "starter",
  "lovable_prompts_remaining": 29,
  "can_use_lovable_prompt": true
}
```

#### **2. Use Prompt:**
```
POST /lovable-prompts/use
```
**Body:**
```json
{
  "user_id": 123,
  "prompt_text": "Your custom prompt"
}
```

## 👤 **User Context Updates**

### **Add These Fields to AuthContext:**
```javascript
const user = {
  // ... existing fields
  
  // NEW fields
  subscription_tier: "starter",           // 'none', 'starter', 'business', 'enterprise'
  subscription_interval: "monthly",       // 'monthly', 'annually'
  lovable_prompts_remaining: 29,
  lovable_prompts_used: 1,
  
  // LEGACY (keep existing)
  tokens_remaining: 10,
  tokens_used: 5
};
```

## 🚀 **Quick Implementation**

### **1. Update AuthContext:**
```javascript
// Add new fields to your user state
const [user, setUser] = useState({
  // ... existing fields
  subscription_tier: 'none',
  lovable_prompts_remaining: 0
});
```

### **2. Add Lovable Prompts Page:**
```javascript
const LovablePrompts = () => {
  const { user } = useAuth();
  
  const usePrompt = async (text) => {
    const response = await fetch('/lovable-prompts/use', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: user.id,
        prompt_text: text
      })
    });
  };
};
```

### **3. Update Dashboard:**
```javascript
// Replace token display with tier info
<div>
  <h3>{user.subscription_tier === 'none' ? 'Free Plan' : user.subscription_tier}</h3>
  <p>Lovable Prompts: {user.lovable_prompts_remaining}</p>
  
  {user.subscription_tier === 'none' && (
    <button onClick={() => navigate('/pricing')}>Upgrade</button>
  )}
</div>
```

## ✅ **What's Ready:**

- ✅ Backend API endpoints implemented
- ✅ Database migration completed
- ✅ User model updated
- ✅ Stripe integration ready

## 🎯 **Next Steps:**

1. Update AuthContext with new user fields
2. Create lovable prompts page
3. Update dashboard to show tier info
4. Test with new API endpoints

**No breaking changes - legacy token system still works!**
