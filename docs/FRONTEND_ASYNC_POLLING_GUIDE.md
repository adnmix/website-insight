# Async Analysis Polling Guide

## Overview

The analyze endpoint now supports **async polling mode** to handle long-running analyses without Heroku's 30-second timeout limit. Instead of waiting for completion, the frontend gets a job ID and polls for status updates.

## Quick Start

```javascript
// 1. Start analysis (returns immediately)
const response = await fetch('/analyze', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({
    website: 'https://example.com',
    analysis_type: 'combined',
    async: true  // Enable polling mode
  })
});

const { job_id, status_endpoint } = await response.json();

// 2. Poll for completion
const pollStatus = async () => {
  const status = await fetch(status_endpoint, {
    headers: { 'Authorization': `Bearer ${token}` }
  });

  const data = await status.json();

  if (data.status === 'completed') {
    // Success - use data.results
    console.log('Analysis complete:', data.results);
  } else if (data.status === 'failed') {
    // Error - show data.error
    console.error('Analysis failed:', data.error);
  } else {
    // Still processing - poll again in 5 seconds
    setTimeout(pollStatus, 5000);
  }
};

pollStatus();
```

## API Endpoints

### POST /analyze (Start Analysis)

**Request:**
```json
{
  "website": "https://example.com",
  "analysis_type": "combined", // "ai", "apify", or "combined"
  "async": true,              // Required for polling mode
  "force_refresh": false      // Optional
}
```

**Response (Immediate):**
```json
{
  "success": true,
  "async": true,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Analysis started for example.com",
  "domain": "example.com",
  "analysis_type": "combined",
  "status_endpoint": "/analysis/status/550e8400-e29b-41d4-a716-446655440000"
}
```

### GET /analysis/status/{job_id} (Poll Status)

**Response (Processing):**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "progress_percent": 25,
  "progress_message": "Running combined analysis",
  "domain": "example.com",
  "analysis_type": "combined",
  "created_at": "2025-09-20T19:08:43.624000",
  "started_at": "2025-09-20T19:08:45.123000"
}
```

**Response (Completed):**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "progress_percent": 100,
  "progress_message": "Analysis completed successfully",
  "domain": "example.com",
  "analysis_type": "combined",
  "results": {
    "apify_data": [...],
    "ai_analysis": {...},
    // Full analysis results
  }
}
```

**Response (Failed):**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "failed",
  "progress_percent": 0,
  "progress_message": "Analysis failed: Invalid website URL",
  "domain": "example.com",
  "analysis_type": "combined",
  "error": "Invalid website URL"
}
```

## Frontend Implementation

### Basic Polling Hook (React)

```javascript
import { useState, useEffect } from 'react';

export function useAsyncAnalysis() {
  const [jobStatus, setJobStatus] = useState(null);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState(null);

  const startAnalysis = async (website, analysisType = 'combined') => {
    try {
      setError(null);
      setJobStatus({ status: 'starting' });

      const response = await fetch('/analyze', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}`
        },
        body: JSON.stringify({
          website,
          analysis_type: analysisType,
          async: true
        })
      });

      const data = await response.json();

      if (!data.success) {
        throw new Error(data.error || 'Failed to start analysis');
      }

      setJobStatus(data);
      setIsPolling(true);

      // Start polling
      pollStatus(data.job_id);

    } catch (err) {
      setError(err.message);
      setJobStatus(null);
    }
  };

  const pollStatus = async (jobId) => {
    try {
      const response = await fetch(`/analysis/status/${jobId}`, {
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('token')}`
        }
      });

      const data = await response.json();
      setJobStatus(data);

      if (data.status === 'completed' || data.status === 'failed') {
        setIsPolling(false);
      } else {
        // Continue polling
        setTimeout(() => pollStatus(jobId), 5000);
      }

    } catch (err) {
      setError('Failed to check status');
      setIsPolling(false);
    }
  };

  const cancelPolling = () => {
    setIsPolling(false);
  };

  return {
    jobStatus,
    isPolling,
    error,
    startAnalysis,
    cancelPolling
  };
}
```

### Usage in Component

```javascript
function AnalysisComponent() {
  const { jobStatus, isPolling, error, startAnalysis } = useAsyncAnalysis();

  const handleAnalyze = () => {
    startAnalysis('https://clickhouse.com', 'combined');
  };

  return (
    <div>
      <button onClick={handleAnalyze} disabled={isPolling}>
        {isPolling ? 'Analyzing...' : 'Start Analysis'}
      </button>

      {error && <div className="error">{error}</div>}

      {jobStatus && (
        <div className="status">
          <div>Status: {jobStatus.status}</div>
          {jobStatus.progress_percent !== undefined && (
            <div>Progress: {jobStatus.progress_percent}%</div>
          )}
          {jobStatus.progress_message && (
            <div>{jobStatus.progress_message}</div>
          )}

          {jobStatus.status === 'completed' && jobStatus.results && (
            <div className="results">
              {/* Render analysis results */}
              <pre>{JSON.stringify(jobStatus.results, null, 2)}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

## Error Handling

### Network Errors
```javascript
const pollStatus = async (jobId) => {
  try {
    const response = await fetch(`/analysis/status/${jobId}`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    // Handle data...

  } catch (err) {
    // Network error - retry after longer delay
    console.error('Poll failed:', err);
    setTimeout(() => pollStatus(jobId), 10000); // 10 seconds
  }
};
```

### Job Failures
```javascript
if (data.status === 'failed') {
  showErrorToast(data.error || 'Analysis failed');
  setIsPolling(false);
}
```

## Best Practices

### Polling Intervals
- **Start:** Every 2-3 seconds (frequent updates)
- **Middle:** Every 5 seconds (normal progress)
- **Long running:** Every 10 seconds (reduce server load)

### UI States
```javascript
const getStatusDisplay = (status) => {
  switch (status) {
    case 'pending': return { text: 'Queued', color: 'yellow' };
    case 'processing': return { text: 'Analyzing', color: 'blue' };
    case 'completed': return { text: 'Complete', color: 'green' };
    case 'failed': return { text: 'Failed', color: 'red' };
    default: return { text: status, color: 'gray' };
  }
};
```

### Timeout Handling
```javascript
const MAX_POLL_TIME = 300000; // 5 minutes
const startTime = Date.now();

// In poll function:
if (Date.now() - startTime > MAX_POLL_TIME) {
  setError('Analysis timed out');
  setIsPolling(false);
  return;
}
```

### Cleanup
```javascript
useEffect(() => {
  return () => {
    // Cleanup polling on unmount
    cancelPolling();
  };
}, []);
```

## Migration from Sync Mode

**Before (Sync):**
```javascript
const data = await analyzeWebsite(website); // Blocks for 30+ seconds
// Use data immediately
```

**After (Async):**
```javascript
const { jobStatus } = useAsyncAnalysis();
startAnalysis(website);
// jobStatus updates automatically via polling
// UI shows progress and handles completion
```

## Testing

Use the provided test script:
```bash
python test_async_analysis.py
```

Or test manually:
```bash
# Start analysis
curl -X POST http://localhost:5000/analyze \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"website":"https://clickhouse.com","analysis_type":"combined","async":true}'

# Poll status (replace JOB_ID)
curl http://localhost:5000/analysis/status/JOB_ID \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Troubleshooting

### Common Issues

**`job_id` is undefined:**
```javascript
// ❌ Wrong - accessing before response
let jobId;
startAnalysis();
console.log(jobId); // undefined!

// ✅ Correct - await response
const response = await fetch('/analyze', {/*...*/});
const data = await response.json();
console.log(data.job_id); // "550e8400-..."
```

**`job_id` undefined in polling function:**
```javascript
// ❌ Wrong - closure issue
function startAnalysis() {
  let jobId;
  fetch('/analyze', {/*...*/})
    .then(r => r.json())
    .then(data => {
      jobId = data.job_id;
      pollStatus(jobId); // jobId is defined here
    });
}

// ✅ Correct - pass jobId properly
function startAnalysis() {
  fetch('/analyze', {/*...*/})
    .then(r => r.json())
    .then(data => {
      const jobId = data.job_id;
      pollStatus(jobId); // jobId is defined
    });
}
```

**Network errors causing undefined:**
```javascript
// ✅ Add error handling
try {
  const response = await fetch('/analyze', {/*...*/});
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  const data = await response.json();

  if (!data.job_id) {
    throw new Error('No job_id in response');
  }

  console.log('Job ID:', data.job_id); // Now defined
} catch (error) {
  console.error('Failed to start analysis:', error);
}
```

**Job stuck in 'pending':**
- Check server logs for background job processing errors
- Verify database connectivity

**401 Unauthorized on status check:**
- Ensure token is valid and included in headers
- Check token expiration

**Timeout on status polling:**
- Implement exponential backoff
- Show user-friendly timeout message

**Memory issues:**
- Monitor server resources during analysis
- Consider analysis size limits

### Debug Mode

Enable debug logging:
```javascript
const DEBUG = true;

if (DEBUG) {
  console.log('Job status:', jobStatus);
  console.log('Polling active:', isPolling);
}
```

## API Reference

- **POST** `/analyze` - Start async analysis
- **GET** `/analysis/status/{job_id}` - Get job status
- **POST** `/analysis/create-tables` - Initialize database (dev only)

All endpoints require `Authorization: Bearer <token>` header except create-tables.
