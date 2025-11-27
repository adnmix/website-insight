# Frontend Tier System Implementation Guide

## 🎯 **Overview**
Convert from token-based to subscription tier system with 6 pricing options and lovable prompts feature.

## 📊 **New Pricing Structure**

| Tier | Monthly | Annually | Lovable Prompts | Features |
|------|---------|----------|-----------------|----------|
| **Starter** | $27 | $228 | 30 | Unlimited searches, 1 user |
| **Business** | $69 | €540 | 100 | Unlimited searches, 2 users |
| **Enterprise** | €119 | €1,044 | Unlimited | Unlimited searches, 4 users |

## 🔧 **Required Frontend Changes**

### **1. Pricing Page (`/pricing`)**

#### **Replace Token System:**
```javascript
// OLD
const plans = [{ name: "10 Tokens", price: 5, currency: "€" }];

// NEW
const [billingInterval, setBillingInterval] = useState('monthly');

const plans = [
  {
    name: "Starter",
    monthly: { price: 27, currency: "USD" },
    annually: { price: 228, currency: "USD", savings: 96 },
    features: ["30 Lovable Prompts", "Unlimited Searches", "1 User"]
  },
  {
    name: "Business", 
    monthly: { price: 69, currency: "USD" },
    annually: { price: 540, currency: "EUR", savings: 312 },
    features: ["100 Lovable Prompts", "Unlimited Searches", "2 Users"]
  },
  {
    name: "Enterprise",
    monthly: { price: 119, currency: "EUR" },
    annually: { price: 1044, currency: "EUR", savings: 384 },
    features: ["Unlimited Lovable Prompts", "Unlimited Searches", "4 Users"]
  }
];
```

#### **Add Monthly/Annual Toggle:**
```jsx
const PricingToggle = () => {
  const [isAnnual, setIsAnnual] = useState(false);
  
  return (
    <div className="pricing-toggle">
      <span className={!isAnnual ? 'active' : ''}>Monthly</span>
      <Switch checked={isAnnual} onChange={setIsAnnual} />
      <span className={isAnnual ? 'active' : ''}>
        Annual <span className="savings">Save up to 27%</span>
      </span>
    </div>
  );
};
```

### **2. User Dashboard (`/dashboard`)**

#### **Replace Token Display:**
```jsx
// OLD
<div className="token-info">
  <span>Tokens: {user.tokens_remaining}</span>
</div>

// NEW
<div className="tier-info">
  <div className="current-tier">
    <h3>{user.subscription_tier === 'none' ? 'Free Plan' : user.subscription_tier}</h3>
    <p>{user.subscription_interval} billing</p>
  </div>
  
  <div className="lovable-prompts">
    <span>Lovable Prompts: {user.lovable_prompts_remaining}</span>
    <span>Used: {user.lovable_prompts_used}</span>
  </div>
  
  {user.subscription_tier === 'none' && (
    <button onClick={upgradeToPaid}>Upgrade to Paid Plan</button>
  )}
</div>
```

### **3. API Integration**

#### **Fetch Plans from Backend:**
```javascript
const fetchPlans = async () => {
  const response = await fetch('/stripe/config');
  const { plans } = await response.json();
  return plans;
};
```

#### **Create Subscription:**
```javascript
const createSubscription = async (tier, interval) => {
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
  window.location.href = url; // Redirect to Stripe checkout
};
```

### **4. Lovable Prompts Feature**

#### **Add New Page (`/lovable-prompts`):**
```jsx
const LovablePrompts = ({ user }) => {
  const [promptText, setPromptText] = useState('');
  const [status, setStatus] = useState(null);
  
  const checkStatus = async () => {
    const response = await fetch(`/lovable-prompts/status?user_id=${user.id}`);
    const data = await response.json();
    setStatus(data);
  };
  
  const usePrompt = async () => {
    const response = await fetch('/lovable-prompts/use', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: user.id,
        prompt_text: promptText
      })
    });
    
    const result = await response.json();
    if (result.success) {
      setPromptText('');
      checkStatus();
    }
  };
  
  return (
    <div className="lovable-prompts">
      <h3>Lovable Prompts</h3>
      <p>Remaining: {status?.lovable_prompts_remaining || 0}</p>
      
      {status?.can_use_lovable_prompt ? (
        <div>
          <textarea
            value={promptText}
            onChange={(e) => setPromptText(e.target.value)}
            placeholder="Enter your custom prompt..."
          />
          <button onClick={usePrompt}>Use Prompt</button>
        </div>
      ) : (
        <p>No lovable prompts available. Upgrade your plan.</p>
      )}
    </div>
  );
};
```

### **5. Demo Mode for Free Users**

#### **Show Demo Data:**
```jsx
const DemoMode = ({ user }) => {
  const demoData = {
    company: "Demo Company Inc.",
    analysis: {
      seo: { score: 85, issues: 3 },
      performance: { score: 92, issues: 1 },
      accessibility: { score: 78, issues: 5 }
    }
  };
  
  if (user.subscription_tier === 'none') {
    return (
      <div className="demo-mode">
        <div className="demo-banner">
          <h3>Demo Mode</h3>
          <p>Showing sample data. Upgrade to analyze your own websites.</p>
        </div>
        
        <WebsiteAnalysis data={demoData} isDemo={true} />
        
        <div className="upgrade-cta">
          <h3>Ready to analyze your own websites?</h3>
          <button onClick={() => navigate('/pricing')}>
            Choose Your Plan
          </button>
        </div>
      </div>
    );
  }
  
  return null;
};
```

### **6. Search Interface Updates**

#### **Update Search Validation:**
```javascript
// OLD
const canSearch = user.tokens_remaining > 0;

// NEW
const canSearch = user.subscription_status === 'active' && 
                 user.subscription_end_date > new Date();
```

### **7. Navigation Updates**

#### **Update Menu Items:**
```jsx
const Navigation = ({ user }) => {
  const menuItems = [
    { label: 'Dashboard', path: '/dashboard' },
    { label: 'Search', path: '/search' },
    ...(user.subscription_tier !== 'none' ? [
      { label: 'Lovable Prompts', path: '/lovable-prompts' }
    ] : []),
    { label: 'Pricing', path: '/pricing' },
    ...(user.subscription_status === 'active' ? [
      { label: 'Subscription', path: '/subscription' }
    ] : [])
  ];
  
  return (
    <nav>
      {menuItems.map(item => (
        <Link key={item.path} to={item.path}>{item.label}</Link>
      ))}
    </nav>
  );
};
```

## 🎨 **CSS Styling**

### **Tier Badges:**
```css
.tier-badge {
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
}

.tier-badge.starter {
  background: #e3f2fd;
  color: #1976d2;
}

.tier-badge.business {
  background: #f3e5f5;
  color: #7b1fa2;
}

.tier-badge.enterprise {
  background: #fff3e0;
  color: #f57c00;
}
```

### **Pricing Toggle:**
```css
.pricing-toggle {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 24px 0;
}

.savings {
  color: #4caf50;
  font-size: 12px;
  margin-left: 4px;
}
```

### **Demo Mode:**
```css
.demo-mode {
  position: relative;
}

.demo-banner {
  background: #fff3cd;
  border: 1px solid #ffeaa7;
  padding: 12px;
  border-radius: 8px;
  margin-bottom: 16px;
}
```

## 🚀 **Implementation Steps**

### **Phase 1: Core Changes**
1. ✅ Update pricing page with 6 subscription options
2. ✅ Add monthly/annual toggle
3. ✅ Update user dashboard to show tier info
4. ✅ Replace token checks with subscription checks

### **Phase 2: New Features**
1. ✅ Add lovable prompts page
2. ✅ Implement demo mode for free users
3. ✅ Add subscription management page

### **Phase 3: Polish**
1. ✅ Update navigation menu
2. ✅ Add tier-specific styling
3. ✅ Test all user flows

## 🔗 **API Endpoints**

### **Get Plans:**
```
GET /stripe/config
```

### **Create Subscription:**
```
POST /stripe/create-subscription
Body: { user_id, tier, interval }
```

### **Lovable Prompts:**
```
GET /lovable-prompts/status?user_id=123
POST /lovable-prompts/use
Body: { user_id, prompt_text }
```

## 📱 **User Flows**

### **Free User Journey:**
1. Sign up → Free account (`subscription_tier = 'none'`)
2. See demo data on dashboard
3. Try to search → Redirect to pricing
4. Choose plan → Stripe checkout
5. Payment success → Active subscription

### **Paid User Journey:**
1. Access to unlimited searches
2. Lovable prompts based on tier
3. Subscription management
4. Upgrade/downgrade options

## ✅ **Testing Checklist**

- [ ] Free users can create accounts
- [ ] Demo mode shows sample data
- [ ] Pricing page displays 6 options correctly
- [ ] Monthly/annual toggle works
- [ ] Subscription creation redirects to Stripe
- [ ] Lovable prompts work for paid users
- [ ] Search validation works for subscriptions
- [ ] Navigation shows correct menu items
- [ ] Tier badges display correctly
- [ ] Upgrade CTAs appear for free users

## 🎯 **Key Benefits**

- **Conversion Funnel**: Free → Paid upgrade path
- **Demo Mode**: Showcase features without payment
- **Flexible Pricing**: 6 options for different needs
- **Lovable Prompts**: Premium feature for paid users
- **Unlimited Searches**: All paid tiers get unlimited access
