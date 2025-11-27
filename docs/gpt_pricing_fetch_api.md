# GPT Pricing Fetch API Documentation

## Overview

The GPT Pricing Fetch API allows admin users to extract pricing plans from websites using OpenAI's GPT-5-nano model with web search capabilities. This endpoint is designed for asynchronous processing due to the time required for GPT API calls.

## Authentication

Both endpoints require:
- **Authentication**: User must be logged in (`@require_auth`)
- **Admin privileges**: User must have admin role (`@require_admin`)

## Endpoints

### 1. Start GPT Pricing Fetch

**Endpoint:** `POST /gpt_pricing_fetch`

**Purpose:** Initiates an asynchronous GPT pricing extraction task for a given website.

**Request Body:**
```json
{
  "website": "example.com"
}
```

**Response (Success - Task Started):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "queued",
  "message": "GPT pricing fetch started",
  "website": "https://example.com"
}
```

**Response (Error):**
```json
{
  "error": "Website parameter is required"
}
```

**HTTP Status Codes:**
- `200`: Task successfully started
- `400`: Invalid request (missing website parameter)
- `500`: Server error

### 2. Check Task Status

**Endpoint:** `GET /gpt_pricing_fetch/<task_id>`

**Purpose:** Check the status of a GPT pricing fetch task and retrieve results when complete.

**Response (Task Queued/Processing):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "website": "https://example.com",
  "created_at": "2025-09-10T15:30:00.000000"
}
```

**Response (Task Completed):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "website": "https://example.com",
  "created_at": "2025-09-10T15:30:00.000000",
  "pricing_data": [
    {
      "plan_name": "Basic",
      "price": 19,
      "currency": "$",
      "billing_period": "monthly",
      "features": ["Feature 1", "Feature 2", "Feature 3"]
    },
    {
      "plan_name": "Pro",
      "price": 49,
      "currency": "$",
      "billing_period": "monthly",
      "features": ["All Basic features", "Advanced feature", "Priority support"]
    }
  ]
}
```

**Response (Task Failed):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "failed",
  "website": "https://example.com",
  "created_at": "2025-09-10T15:30:00.000000",
  "error": "Failed to parse GPT response as JSON: Invalid JSON format"
}
```

**HTTP Status Codes:**
- `200`: Task status retrieved successfully
- `404`: Task not found
- `500`: Server error

## Task Status Values

- `"queued"`: Task has been created and is waiting to start
- `"processing"`: Task is currently running (GPT API call in progress)
- `"completed"`: Task finished successfully, pricing_data available
- `"failed"`: Task encountered an error, check error field

## Frontend Integration

### Basic Usage Pattern

```javascript
// 1. Start the pricing fetch task
async function startPricingFetch(website) {
  try {
    const response = await fetch('/gpt_pricing_fetch', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${authToken}` // Include your auth token
      },
      body: JSON.stringify({ website })
    });

    const result = await response.json();

    if (response.ok) {
      return result.task_id; // Start polling with this task ID
    } else {
      throw new Error(result.error);
    }
  } catch (error) {
    console.error('Failed to start pricing fetch:', error);
    throw error;
  }
}

// 2. Poll for task completion
async function pollPricingTask(taskId) {
  try {
    const response = await fetch(`/gpt_pricing_fetch/${taskId}`, {
      headers: {
        'Authorization': `Bearer ${authToken}` // Include your auth token
      }
    });

    const result = await response.json();

    if (response.ok) {
      return result;
    } else {
      throw new Error(result.error);
    }
  } catch (error) {
    console.error('Failed to check task status:', error);
    throw error;
  }
}

// 3. Complete workflow example
async function fetchPricingPlans(website) {
  try {
    // Start the task
    const taskId = await startPricingFetch(website);
    console.log('Task started:', taskId);

    // Poll every 10 seconds until completion
    return new Promise((resolve, reject) => {
      const pollInterval = setInterval(async () => {
        try {
          const status = await pollPricingTask(taskId);

          if (status.status === 'completed') {
            clearInterval(pollInterval);
            resolve(status.pricing_data);
          } else if (status.status === 'failed') {
            clearInterval(pollInterval);
            reject(new Error(status.error));
          } else {
            console.log('Task status:', status.status);
          }
        } catch (error) {
          clearInterval(pollInterval);
          reject(error);
        }
      }, 10000); // Poll every 10 seconds

      // Optional: Set a timeout (e.g., 5 minutes)
      setTimeout(() => {
        clearInterval(pollInterval);
        reject(new Error('Pricing fetch timeout'));
      }, 300000);
    });
  } catch (error) {
    console.error('Pricing fetch failed:', error);
    throw error;
  }
}
```

### React Hook Example

```javascript
import { useState, useEffect } from 'react';

function usePricingFetch() {
  const [taskId, setTaskId] = useState(null);
  const [status, setStatus] = useState(null);
  const [pricingData, setPricingData] = useState(null);
  const [error, setError] = useState(null);

  const startFetch = async (website) => {
    try {
      setError(null);
      setPricingData(null);

      const response = await fetch('/gpt_pricing_fetch', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('authToken')}`
        },
        body: JSON.stringify({ website })
      });

      const result = await response.json();

      if (response.ok) {
        setTaskId(result.task_id);
        setStatus('queued');
      } else {
        setError(result.error);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    if (!taskId) return;

    const pollInterval = setInterval(async () => {
      try {
        const response = await fetch(`/gpt_pricing_fetch/${taskId}`, {
          headers: {
            'Authorization': `Bearer ${localStorage.getItem('authToken')}`
          }
        });

        const result = await response.json();

        if (response.ok) {
          setStatus(result.status);

          if (result.status === 'completed') {
            setPricingData(result.pricing_data);
            clearInterval(pollInterval);
          } else if (result.status === 'failed') {
            setError(result.error);
            clearInterval(pollInterval);
          }
        } else {
          setError(result.error);
          clearInterval(pollInterval);
        }
      } catch (err) {
        setError(err.message);
        clearInterval(pollInterval);
      }
    }, 10000); // Poll every 10 seconds

    return () => clearInterval(pollInterval);
  }, [taskId]);

  return {
    startFetch,
    status,
    pricingData,
    error,
    isLoading: status === 'queued' || status === 'processing'
  };
}
```

## Data Format

The `pricing_data` returned when a task completes follows this structure:

```json
[
  {
    "plan_name": "Basic Plan",
    "price": 19,
    "currency": "$",
    "billing_period": "monthly",
    "features": [
      "Feature 1",
      "Feature 2",
      "Feature 3"
    ]
  },
  {
    "plan_name": "Pro Plan",
    "price": 49,
    "currency": "$",
    "billing_period": "monthly",
    "features": [
      "All Basic features",
      "Advanced feature",
      "Priority support"
    ]
  }
]
```

This format matches the existing pricing data structure used throughout the application.

## Error Handling

### Common Error Scenarios

1. **Authentication Error**: User not logged in or not an admin
2. **Invalid Website**: Empty or malformed website parameter
3. **GPT API Error**: Issues with OpenAI API (rate limits, network issues)
4. **JSON Parsing Error**: GPT response not in expected JSON format
5. **Task Not Found**: Invalid task ID provided

### Best Practices

1. **Always include Authorization header** with valid auth token
2. **Validate website input** before sending request
3. **Implement polling timeout** (e.g., 5 minutes maximum)
4. **Handle all error cases** gracefully in UI
5. **Show loading states** during polling
6. **Clean up polling intervals** when component unmounts

## Rate Limiting

The GPT API calls may be subject to rate limiting. The endpoint includes retry logic, but consider implementing client-side rate limiting as well.

## Notes

- Tasks are stored in memory and will be lost on server restart
- GPT responses may vary in quality and format
- Web search capability allows GPT to access current website content
- Processing time varies based on website complexity and GPT API response time
