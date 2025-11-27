# GPT Pricing Fetch Polling Guide

## Overview

This guide provides detailed instructions for implementing polling with the GPT Pricing Fetch API. The API uses asynchronous processing, so the frontend must poll for task completion.

## Polling Basics

### Task Lifecycle
```
POST /gpt_pricing_fetch → queued → processing → completed OR failed
     ↓ (immediate)       ↓ (starts)      ↓ (GPT API)      ↓ (done)
  Returns task_id      Background      Web search       Final status
                       thread starts   & extraction     + results
```

### Key Principles
- **Start polling immediately** after receiving `task_id`
- **Poll every 10 seconds** for optimal user experience
- **Stop polling** when status is `completed` or `failed`
- **Implement timeout** to prevent infinite polling
- **Handle all error cases** gracefully

## Implementation Guide

### 1. Start the Task

```javascript
async function startPricingFetch(website) {
  const response = await fetch('/gpt_pricing_fetch', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${authToken}`
    },
    body: JSON.stringify({ website })
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to start pricing fetch');
  }

  return await response.json(); // { task_id, status, message, website }
}
```

### 2. Implement Polling Function

```javascript
async function pollPricingTask(taskId) {
  const response = await fetch(`/gpt_pricing_fetch/${taskId}`, {
    headers: {
      'Authorization': `Bearer ${authToken}`
    }
  });

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error('Task not found');
    }
    const error = await response.json();
    throw new Error(error.error || 'Failed to check task status');
  }

  return await response.json();
}
```

### 3. Complete Polling Workflow

```javascript
async function fetchPricingWithPolling(website) {
  // Step 1: Start the task
  console.log('🚀 Starting GPT pricing fetch...');
  const taskData = await startPricingFetch(website);
  const { task_id: taskId } = taskData;

  console.log(`📋 Task created: ${taskId}`);
  console.log(`🌐 Website: ${taskData.website}`);

  return new Promise((resolve, reject) => {
    let pollCount = 0;
    const maxPolls = 60; // 10 minutes timeout (60 * 10s)
    const pollInterval = 10000; // 10 seconds

    const pollTimer = setInterval(async () => {
      try {
        pollCount++;
        console.log(`🔄 Poll #${pollCount} - Checking status...`);

        const status = await pollPricingTask(taskId);

        // Step 2: Check completion status
        if (status.status === 'completed') {
          console.log('✅ Task completed successfully!');
          clearInterval(pollTimer);
          resolve({
            success: true,
            pricingData: status.pricing_data,
            taskId,
            totalPolls: pollCount,
            duration: pollCount * 10 // seconds
          });
          return;
        }

        // Step 3: Check failure status
        if (status.status === 'failed') {
          console.log('❌ Task failed');
          clearInterval(pollTimer);
          reject(new Error(status.error || 'Pricing fetch failed'));
          return;
        }

        // Step 4: Log progress
        console.log(`⏳ Status: ${status.status} (${pollCount}/${maxPolls} polls)`);

        // Step 5: Check timeout
        if (pollCount >= maxPolls) {
          console.log('⏰ Timeout reached');
          clearInterval(pollTimer);
          reject(new Error('Pricing fetch timeout - please try again'));
          return;
        }

      } catch (error) {
        console.error(`❌ Poll error: ${error.message}`);
        clearInterval(pollTimer);
        reject(error);
      }
    }, pollInterval);

    // Cleanup on unmount (if in React component)
    return () => {
      clearInterval(pollTimer);
    };
  });
}
```

## React Hook Implementation

```javascript
import { useState, useEffect, useRef } from 'react';

export function usePricingFetch() {
  const [taskId, setTaskId] = useState(null);
  const [status, setStatus] = useState(null);
  const [pricingData, setPricingData] = useState(null);
  const [error, setError] = useState(null);
  const [isPolling, setIsPolling] = useState(false);
  const pollCountRef = useRef(0);
  const pollTimerRef = useRef(null);

  const startFetch = async (website) => {
    try {
      setError(null);
      setPricingData(null);
      setStatus(null);
      pollCountRef.current = 0;

      const response = await fetch('/gpt_pricing_fetch', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('authToken')}`
        },
        body: JSON.stringify({ website })
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Failed to start pricing fetch');
      }

      setTaskId(result.task_id);
      setStatus('queued');
      setIsPolling(true);

      return result.task_id;
    } catch (err) {
      setError(err.message);
      setIsPolling(false);
      throw err;
    }
  };

  const stopPolling = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    setIsPolling(false);
  };

  useEffect(() => {
    if (!taskId || !isPolling) return;

    const pollInterval = 10000; // 10 seconds
    const maxPolls = 60; // 10 minutes

    pollTimerRef.current = setInterval(async () => {
      try {
        pollCountRef.current += 1;

        const response = await fetch(`/gpt_pricing_fetch/${taskId}`, {
          headers: {
            'Authorization': `Bearer ${localStorage.getItem('authToken')}`
          }
        });

        const result = await response.json();

        if (!response.ok) {
          setError(result.error || 'Failed to check task status');
          stopPolling();
          return;
        }

        setStatus(result.status);

        if (result.status === 'completed') {
          setPricingData(result.pricing_data);
          setIsPolling(false);
          stopPolling();
        } else if (result.status === 'failed') {
          setError(result.error || 'Pricing fetch failed');
          setIsPolling(false);
          stopPolling();
        } else if (pollCountRef.current >= maxPolls) {
          setError('Pricing fetch timeout - please try again');
          setIsPolling(false);
          stopPolling();
        }

      } catch (err) {
        setError(err.message);
        setIsPolling(false);
        stopPolling();
      }
    }, pollInterval);

    return () => stopPolling();
  }, [taskId, isPolling]);

  return {
    startFetch,
    stopPolling,
    taskId,
    status,
    pricingData,
    error,
    isPolling,
    pollCount: pollCountRef.current
  };
}
```

## When to Stop Polling

### ✅ Stop on Success
```javascript
if (status.status === 'completed') {
  clearInterval(pollTimer);
  resolve(status.pricing_data);
}
```

### ❌ Stop on Failure
```javascript
if (status.status === 'failed') {
  clearInterval(pollTimer);
  reject(new Error(status.error));
}
```

### ⏰ Stop on Timeout
```javascript
const maxPolls = 60; // 10 minutes
if (pollCount >= maxPolls) {
  clearInterval(pollTimer);
  reject(new Error('Timeout'));
}
```

### 🚫 Stop on Error
```javascript
} catch (error) {
  clearInterval(pollTimer);
  reject(error);
}
```

## Polling Intervals & Best Practices

### Recommended Intervals
- **Development**: 5 seconds (for faster feedback)
- **Production**: 10 seconds (balance between UX and API load)
- **Slow networks**: 15-20 seconds (reduce server load)

### Adaptive Polling (Advanced)
```javascript
function getPollInterval(pollCount) {
  // Start fast, slow down over time
  if (pollCount < 6) return 5000;  // First 30s: 5s intervals
  if (pollCount < 12) return 10000; // Next 60s: 10s intervals
  return 15000; // After 2min: 15s intervals
}
```

## Error Handling During Polling

### Network Errors
```javascript
try {
  const status = await pollPricingTask(taskId);
  // Handle success
} catch (error) {
  if (error.message.includes('network') || error.message.includes('fetch')) {
    // Retry logic or user notification
    console.warn('Network error, continuing to poll...');
    return; // Continue polling
  } else {
    // Stop polling on other errors
    stopPolling();
    setError(error.message);
  }
}
```

### Authentication Errors
```javascript
if (response.status === 401) {
  stopPolling();
  // Redirect to login or refresh token
  redirectToLogin();
}
```

### Server Errors (5xx)
```javascript
if (response.status >= 500) {
  // Exponential backoff
  const retryDelay = Math.min(1000 * Math.pow(2, retryCount), 30000);
  setTimeout(() => pollAgain(), retryDelay);
}
```

## UI State Management

### Loading States
```javascript
const getStatusMessage = (status) => {
  switch (status) {
    case 'queued': return 'Starting pricing analysis...';
    case 'processing': return 'Analyzing website with AI...';
    case 'completed': return 'Analysis complete!';
    case 'failed': return 'Analysis failed';
    default: return 'Preparing...';
  }
};

// Progress indicator
const getProgressPercentage = (status, pollCount) => {
  if (status === 'completed') return 100;
  if (status === 'failed') return 0;
  // Estimate based on poll count (rough approximation)
  return Math.min(pollCount * 5, 90); // Max 90% until actually complete
};
```

### User Feedback
```javascript
// Show estimated time remaining
const getEstimatedTimeRemaining = (pollCount) => {
  const avgCompletionPolls = 15; // Based on historical data
  const remainingPolls = Math.max(0, avgCompletionPolls - pollCount);
  return remainingPolls * 10; // seconds
};
```

## Performance Considerations

### Memory Management
```javascript
// Clean up on component unmount
useEffect(() => {
  return () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
    }
  };
}, []);
```

### Rate Limiting
- **Frontend**: Don't poll more than once per 5 seconds
- **Backend**: Consider implementing rate limits per user/IP
- **UI**: Disable start button while polling is active

### Concurrent Requests
```javascript
// Prevent multiple simultaneous requests
const [isLoading, setIsLoading] = useState(false);

const handleStartFetch = async (website) => {
  if (isLoading) return;
  setIsLoading(true);
  try {
    await startFetch(website);
  } finally {
    setIsLoading(false);
  }
};
```

## Edge Cases & Troubleshooting

### Task Not Found (404)
```javascript
if (response.status === 404) {
  setError('Task expired or not found. Please try again.');
  stopPolling();
}
```

### Server Restart During Polling
- Tasks are stored in memory only
- Server restart clears all tasks
- Frontend should handle 404 gracefully
- Consider showing "Session expired, please try again"

### Long-Running Tasks
- GPT API calls can take 30-120 seconds
- Set reasonable timeouts (5-10 minutes)
- Show progress indicators
- Allow users to cancel if needed

### Multiple Tabs/Windows
- Each tab creates separate tasks
- Consider localStorage to share task state
- Or show warning about concurrent requests

## Testing Polling Logic

### Unit Test Example
```javascript
describe('Pricing Fetch Polling', () => {
  it('should stop polling on completion', async () => {
    // Mock completed response
    mockFetchResponse({ status: 'completed', pricing_data: [...] });

    const result = await fetchPricingWithPolling('example.com');
    expect(result.success).toBe(true);
    expect(result.pricingData).toBeDefined();
  });

  it('should stop polling on failure', async () => {
    mockFetchResponse({ status: 'failed', error: 'API Error' });

    await expect(fetchPricingWithPolling('example.com')).rejects.toThrow('API Error');
  });

  it('should timeout after max polls', async () => {
    mockFetchResponse({ status: 'processing' }); // Always processing

    await expect(fetchPricingWithPolling('example.com')).rejects.toThrow('timeout');
  });
});
```

## Monitoring & Debugging

### Debug Logging
```javascript
const DEBUG = process.env.NODE_ENV === 'development';

const logPoll = (message, data) => {
  if (DEBUG) {
    console.log(`[POLL] ${message}`, data);
  }
};
```

### Performance Monitoring
```javascript
// Track polling metrics
const metrics = {
  totalPolls: 0,
  successfulPolls: 0,
  failedPolls: 0,
  averageDuration: 0
};
```

This comprehensive polling guide ensures reliable, user-friendly integration with the GPT Pricing Fetch API. Remember to always handle errors gracefully and provide clear feedback to users about the polling status.


