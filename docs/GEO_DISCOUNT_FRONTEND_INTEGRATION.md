# Frontend Integration Guide - Geo-Based Discount

## Quick Start

This guide shows you how to integrate the geo-based discount system into your frontend application.

---

## 1. Simple Banner Implementation

### HTML + JavaScript

```html
<!DOCTYPE html>
<html>
<head>
    <title>Pricing Page</title>
    <style>
        .discount-banner {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            text-align: center;
            border-radius: 8px;
            margin: 20px;
            animation: slideDown 0.5s ease-out;
        }
        
        @keyframes slideDown {
            from {
                opacity: 0;
                transform: translateY(-20px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }
        
        .discount-code {
            background: rgba(255, 255, 255, 0.2);
            padding: 10px 20px;
            border-radius: 4px;
            display: inline-block;
            margin: 10px 0;
            font-size: 1.2em;
            font-weight: bold;
        }
    </style>
</head>
<body>
    <div id="discount-container"></div>
    
    <!-- Your pricing content here -->
    
    <script>
        // Check for geo-discount on page load
        async function checkGeoDiscount() {
            try {
                const response = await fetch('https://dev.zeltadata.com/api/geo/check-discount');
                const data = await response.json();
                
                if (data.eligible) {
                    showDiscountBanner(data);
                    // Save discount code for checkout
                    sessionStorage.setItem('discount_code', data.discount_code);
                    sessionStorage.setItem('discount_percent', data.discount_percent);
                }
            } catch (error) {
                console.error('Failed to check discount:', error);
            }
        }
        
        function showDiscountBanner(discountData) {
            const container = document.getElementById('discount-container');
            container.innerHTML = `
                <div class="discount-banner">
                    <h2>🎉 ${discountData.message}</h2>
                    <p>You're eligible for a special discount!</p>
                    <div class="discount-code">${discountData.discount_code}</div>
                    <p>Use this code at checkout to get ${discountData.discount_percent}% off</p>
                </div>
            `;
        }
        
        // Run on page load
        checkGeoDiscount();
    </script>
</body>
</html>
```

---

## 2. React Implementation

### Basic React Hook

```typescript
// hooks/useGeoDiscount.ts
import { useState, useEffect } from 'react';

export interface GeoDiscountInfo {
  eligible: boolean;
  country: string;
  country_name: string;
  discount_code: string | null;
  discount_percent: number;
  message: string | null;
  currency?: string;
  region?: string;
}

export function useGeoDiscount() {
  const [discountInfo, setDiscountInfo] = useState<GeoDiscountInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const checkDiscount = async () => {
      try {
        const response = await fetch('https://dev.zeltadata.com/api/geo/check-discount');
        
        if (!response.ok) {
          throw new Error('Failed to check discount eligibility');
        }
        
        const data = await response.json();
        setDiscountInfo(data);
        
        // Store in sessionStorage for checkout page
        if (data.eligible) {
          sessionStorage.setItem('discount_code', data.discount_code);
          sessionStorage.setItem('discount_percent', data.discount_percent.toString());
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unknown error');
        console.error('Geo-discount check failed:', err);
      } finally {
        setLoading(false);
      }
    };

    checkDiscount();
  }, []);

  return { discountInfo, loading, error };
}
```

### Discount Banner Component

```typescript
// components/DiscountBanner.tsx
import React from 'react';
import { useGeoDiscount } from '../hooks/useGeoDiscount';

export function DiscountBanner() {
  const { discountInfo, loading, error } = useGeoDiscount();

  if (loading || error || !discountInfo?.eligible) {
    return null;
  }

  return (
    <div className="bg-gradient-to-r from-purple-600 to-indigo-600 text-white p-6 rounded-lg shadow-lg animate-slide-down">
      <div className="text-center">
        <h2 className="text-2xl font-bold mb-2">
          {discountInfo.message}
        </h2>
        <p className="mb-4">
          You're eligible for a special discount from {discountInfo.country_name}!
        </p>
        <div className="bg-white/20 backdrop-blur-sm rounded px-6 py-3 inline-block">
          <code className="text-xl font-mono font-bold">
            {discountInfo.discount_code}
          </code>
        </div>
        <p className="mt-4 text-sm opacity-90">
          Get {discountInfo.discount_percent}% off all plans!
        </p>
      </div>
    </div>
  );
}
```

### Pricing Page Integration

```typescript
// pages/Pricing.tsx
import React from 'react';
import { DiscountBanner } from '../components/DiscountBanner';
import { useGeoDiscount } from '../hooks/useGeoDiscount';

export function PricingPage() {
  const { discountInfo } = useGeoDiscount();
  
  const calculateDiscountedPrice = (originalPrice: number) => {
    if (!discountInfo?.eligible) return originalPrice;
    return originalPrice * (1 - discountInfo.discount_percent / 100);
  };

  return (
    <div className="container mx-auto px-4 py-8">
      <DiscountBanner />
      
      <h1 className="text-4xl font-bold text-center my-8">Choose Your Plan</h1>
      
      <div className="grid md:grid-cols-3 gap-8">
        {/* Starter Plan */}
        <div className="border rounded-lg p-6">
          <h3 className="text-2xl font-bold">Starter</h3>
          <div className="my-4">
            {discountInfo?.eligible && (
              <div className="text-sm text-gray-500 line-through">
                ${29}/month
              </div>
            )}
            <div className="text-3xl font-bold">
              ${calculateDiscountedPrice(29).toFixed(2)}/month
            </div>
            {discountInfo?.eligible && (
              <div className="text-green-600 font-semibold">
                Save {discountInfo.discount_percent}%!
              </div>
            )}
          </div>
          <button className="w-full bg-blue-600 text-white py-2 rounded">
            Get Started
          </button>
        </div>
        
        {/* Business Plan */}
        <div className="border-2 border-blue-600 rounded-lg p-6">
          <div className="bg-blue-600 text-white text-xs font-bold px-3 py-1 rounded-full inline-block mb-2">
            POPULAR
          </div>
          <h3 className="text-2xl font-bold">Business</h3>
          <div className="my-4">
            {discountInfo?.eligible && (
              <div className="text-sm text-gray-500 line-through">
                ${79}/month
              </div>
            )}
            <div className="text-3xl font-bold">
              ${calculateDiscountedPrice(79).toFixed(2)}/month
            </div>
            {discountInfo?.eligible && (
              <div className="text-green-600 font-semibold">
                Save {discountInfo.discount_percent}%!
              </div>
            )}
          </div>
          <button className="w-full bg-blue-600 text-white py-2 rounded">
            Get Started
          </button>
        </div>
        
        {/* Enterprise Plan */}
        <div className="border rounded-lg p-6">
          <h3 className="text-2xl font-bold">Enterprise</h3>
          <div className="my-4">
            {discountInfo?.eligible && (
              <div className="text-sm text-gray-500 line-through">
                ${199}/month
              </div>
            )}
            <div className="text-3xl font-bold">
              ${calculateDiscountedPrice(199).toFixed(2)}/month
            </div>
            {discountInfo?.eligible && (
              <div className="text-green-600 font-semibold">
                Save {discountInfo.discount_percent}%!
              </div>
            )}
          </div>
          <button className="w-full bg-blue-600 text-white py-2 rounded">
            Get Started
          </button>
        </div>
      </div>
    </div>
  );
}
```

---

## 3. Checkout Integration

### Auto-apply Discount Code

```typescript
// components/CheckoutForm.tsx
import React, { useEffect, useState } from 'react';

export function CheckoutForm() {
  const [discountCode, setDiscountCode] = useState('');
  
  useEffect(() => {
    // Auto-fill discount code from sessionStorage
    const savedCode = sessionStorage.getItem('discount_code');
    if (savedCode) {
      setDiscountCode(savedCode);
    }
  }, []);
  
  const handleCheckout = async () => {
    const response = await fetch('https://dev.zeltadata.com/checkout/create-session', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${yourAuthToken}`
      },
      body: JSON.stringify({
        plan: 'business',
        discount_code: discountCode || null
      })
    });
    
    const { sessionId } = await response.json();
    // Redirect to Stripe Checkout
    stripe.redirectToCheckout({ sessionId });
  };
  
  return (
    <div className="max-w-md mx-auto p-6">
      <h2 className="text-2xl font-bold mb-4">Checkout</h2>
      
      <div className="mb-4">
        <label className="block text-sm font-medium mb-2">
          Discount Code
        </label>
        <input
          type="text"
          value={discountCode}
          onChange={(e) => setDiscountCode(e.target.value)}
          className="w-full border rounded px-3 py-2"
          placeholder="Enter discount code"
        />
        {discountCode && (
          <p className="text-green-600 text-sm mt-1">
            ✓ Code applied: {discountCode}
          </p>
        )}
      </div>
      
      <button
        onClick={handleCheckout}
        className="w-full bg-blue-600 text-white py-3 rounded font-semibold"
      >
        Complete Purchase
      </button>
    </div>
  );
}
```

---

## 4. Vue.js Implementation

```vue
<!-- components/DiscountBanner.vue -->
<template>
  <div
    v-if="discountInfo?.eligible"
    class="discount-banner"
  >
    <h2>{{ discountInfo.message }}</h2>
    <p>You're eligible for a special discount!</p>
    <div class="discount-code">
      {{ discountInfo.discount_code }}
    </div>
    <p>Use this code at checkout to get {{ discountInfo.discount_percent }}% off</p>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';

interface DiscountInfo {
  eligible: boolean;
  country: string;
  country_name: string;
  discount_code: string | null;
  discount_percent: number;
  message: string | null;
}

const discountInfo = ref<DiscountInfo | null>(null);
const loading = ref(true);

onMounted(async () => {
  try {
    const response = await fetch('https://dev.zeltadata.com/api/geo/check-discount');
    const data = await response.json();
    discountInfo.value = data;
    
    if (data.eligible) {
      sessionStorage.setItem('discount_code', data.discount_code);
      sessionStorage.setItem('discount_percent', data.discount_percent);
    }
  } catch (error) {
    console.error('Failed to check discount:', error);
  } finally {
    loading.value = false;
  }
});
</script>

<style scoped>
.discount-banner {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 20px;
  text-align: center;
  border-radius: 8px;
  margin: 20px 0;
  animation: slideDown 0.5s ease-out;
}

.discount-code {
  background: rgba(255, 255, 255, 0.2);
  padding: 10px 20px;
  border-radius: 4px;
  display: inline-block;
  margin: 10px 0;
  font-size: 1.2em;
  font-weight: bold;
}

@keyframes slideDown {
  from {
    opacity: 0;
    transform: translateY(-20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
```

---

## 5. Best Practices

### Caching

```typescript
// Cache the discount check result to avoid repeated API calls
const CACHE_KEY = 'geo_discount_cache';
const CACHE_DURATION = 24 * 60 * 60 * 1000; // 24 hours

function getCachedDiscount() {
  const cached = localStorage.getItem(CACHE_KEY);
  if (!cached) return null;
  
  const { data, timestamp } = JSON.parse(cached);
  if (Date.now() - timestamp > CACHE_DURATION) {
    localStorage.removeItem(CACHE_KEY);
    return null;
  }
  
  return data;
}

function cacheDiscount(data: any) {
  localStorage.setItem(CACHE_KEY, JSON.stringify({
    data,
    timestamp: Date.now()
  }));
}

export function useGeoDiscount() {
  const [discountInfo, setDiscountInfo] = useState(getCachedDiscount());
  const [loading, setLoading] = useState(!discountInfo);
  
  useEffect(() => {
    if (discountInfo) return; // Use cached data
    
    fetch('https://dev.zeltadata.com/api/geo/check-discount')
      .then(res => res.json())
      .then(data => {
        setDiscountInfo(data);
        cacheDiscount(data);
        setLoading(false);
      });
  }, []);
  
  return { discountInfo, loading };
}
```

### Error Handling

```typescript
function useGeoDiscount() {
  const [discountInfo, setDiscountInfo] = useState(null);
  const [error, setError] = useState(null);
  
  useEffect(() => {
    fetch('https://dev.zeltadata.com/api/geo/check-discount')
      .then(res => {
        if (!res.ok) throw new Error('Failed to fetch');
        return res.json();
      })
      .then(setDiscountInfo)
      .catch(err => {
        setError(err);
        // Gracefully degrade - just don't show discount
        console.warn('Discount check failed:', err);
      });
  }, []);
  
  return { discountInfo, error };
}
```

### Performance Optimization

```typescript
// Load discount check in the background, don't block render
function useGeoDiscount() {
  const [discountInfo, setDiscountInfo] = useState(null);
  
  useEffect(() => {
    // Use requestIdleCallback to avoid blocking main thread
    if ('requestIdleCallback' in window) {
      requestIdleCallback(() => {
        fetch('https://dev.zeltadata.com/api/geo/check-discount')
          .then(res => res.json())
          .then(setDiscountInfo);
      });
    } else {
      // Fallback for browsers that don't support requestIdleCallback
      setTimeout(() => {
        fetch('https://dev.zeltadata.com/api/geo/check-discount')
          .then(res => res.json())
          .then(setDiscountInfo);
      }, 100);
    }
  }, []);
  
  return discountInfo;
}
```

---

## 6. Analytics Tracking

```typescript
// Track discount impressions and usage
function useGeoDiscount() {
  const [discountInfo, setDiscountInfo] = useState(null);
  
  useEffect(() => {
    fetch('https://dev.zeltadata.com/api/geo/check-discount')
      .then(res => res.json())
      .then(data => {
        setDiscountInfo(data);
        
        // Track in your analytics
        if (data.eligible) {
          // Google Analytics
          gtag('event', 'discount_eligible', {
            country: data.country,
            discount_percent: data.discount_percent
          });
          
          // Or your custom analytics
          analytics.track('Discount Shown', {
            country: data.country_name,
            discount_code: data.discount_code,
            discount_percent: data.discount_percent
          });
        }
      });
  }, []);
  
  return discountInfo;
}

// Track when user uses the discount
function handleCheckout(discountCode: string) {
  if (discountCode) {
    analytics.track('Discount Applied', {
      discount_code: discountCode
    });
  }
  
  // Proceed with checkout...
}
```

---

## 7. Testing

```typescript
// Mock for testing
export function mockGeoDiscountAPI(eligible: boolean) {
  global.fetch = jest.fn(() =>
    Promise.resolve({
      json: () => Promise.resolve({
        eligible,
        country: eligible ? 'IN' : 'US',
        country_name: eligible ? 'India' : 'United States',
        discount_code: eligible ? 'EMERGING70' : null,
        discount_percent: eligible ? 70 : 0,
        message: eligible ? '🎉 Special 70% discount for India!' : null
      })
    })
  );
}

// Test
test('shows discount banner for eligible country', async () => {
  mockGeoDiscountAPI(true);
  render(<PricingPage />);
  
  await waitFor(() => {
    expect(screen.getByText(/Special 70% discount/)).toBeInTheDocument();
    expect(screen.getByText('EMERGING70')).toBeInTheDocument();
  });
});
```

---

## Support

For more details, see:
- **API Documentation:** `docs/GEO_DISCOUNT_API.md`
- **Implementation Summary:** `GEO_DISCOUNT_IMPLEMENTATION_SUMMARY.md`
- **Test Scripts:** `test_geo_discount.py` or `test_geo_discount.ps1`






