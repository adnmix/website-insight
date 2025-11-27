# Zelta SaaS Analysis Automation

This automation system helps you analyze all your SaaS companies using the Zelta API with combined analysis type.

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements_automation.txt
```

### 2. Test API Connection
Before running the full automation, test your connection:
```bash
python test_api_connection.py
```

### 3. Run Automation

#### Option A: Single Category (Test with General_B2C_SaaS)
```bash
python automate_analysis.py
```

#### Option B: All Categories
```bash
python automate_all_categories.py
```

## 📁 Scripts Overview

### `test_api_connection.py`
- Tests API connectivity
- Verifies analysis endpoint works
- Tests with actual website from your data
- **Run this first to ensure everything works**

### `automate_analysis.py`
- Analyzes **General_B2C_SaaS.json** category
- Uses `analysis_type: "combined"` (as per your preference)
- Includes retry logic and error handling
- Saves results to `analysis_results_General_B2C_SaaS.json`

### `automate_all_categories.py`
- Processes **all 63 JSON files** in `generated_companies/`
- Interactive mode selection:
  - **Test Mode**: 5 websites per category
  - **Full Mode**: All websites
  - **Custom Mode**: Specify number per category
- Comprehensive logging and progress tracking
- Saves individual results + overall summary

## ⚙️ Configuration

### API Settings
- **Base URL**: `https://dev.zeltadata.com`
- **Analysis Type**: Always `"combined"` (as per your preference)
- **Timeout**: 60 seconds per request
- **Delay**: 2 seconds between requests (respectful to API)

### Retry Logic
- **Max Retries**: 3 attempts per website
- **Retry Delay**: 4 seconds (2x normal delay)
- **Error Handling**: Comprehensive logging of all failures

## 📊 Output Files

### Individual Category Results
- `analysis_results_[CategoryName].json`
- Contains all analysis results for that category
- Includes both successful and failed analyses

### Overall Summary
- `analysis_summary_[Timestamp].json`
- Summary statistics across all categories
- Success rates and totals

### Log Files
- `analysis_automation.log` (single category)
- `automation_all_categories_[Timestamp].log` (all categories)
- Detailed progress and error tracking

## 🔄 Resume Capability

The scripts automatically:
- Check for existing results
- Skip already analyzed websites
- Resume from where they left off
- Merge new results with existing ones

## 📈 Progress Tracking

Real-time progress updates:
- Current website being analyzed
- Success/failure counts
- Periodic saves (every 10 analyses)
- Overall completion percentage

## 🛡️ Error Handling

- **Network errors**: Automatic retry with exponential backoff
- **API errors**: Detailed error logging
- **File errors**: Graceful handling with warnings
- **Interruption**: Safe shutdown with progress preservation

## 🎯 Example Usage

### Test Run (Recommended First)
```bash
# 1. Test connection
python test_api_connection.py

# 2. Test with single category
python automate_analysis.py

# 3. If successful, run all categories in test mode
python automate_all_categories.py
# Choose option 1 (Test mode - 5 websites per category)
```

### Full Production Run
```bash
python automate_all_categories.py
# Choose option 2 (Full mode - all websites)
```

## 📋 Expected Results

For each website, you'll get:
- Company information
- Pricing data
- Financial estimates (MRR/ARR)
- Traffic and SEO data
- AI-powered analysis insights

## ⚠️ Important Notes

1. **Rate Limiting**: 2-second delay between requests to be respectful to the API
2. **Analysis Type**: Always uses `"combined"` as per your preference
3. **Resume**: Can safely interrupt and resume later
4. **Logging**: Comprehensive logs for debugging and monitoring
5. **Storage**: Results are saved locally in JSON format

## 🆘 Troubleshooting

### API Connection Issues
- Check internet connection
- Verify API endpoint is accessible
- Run `test_api_connection.py` first

### Memory Issues
- For large datasets, consider running in smaller batches
- Use test mode first to verify functionality

### File Permission Issues
- Ensure write permissions in the current directory
- Check available disk space

## 📞 Support

If you encounter issues:
1. Check the log files for detailed error messages
2. Run the test script to verify API connectivity
3. Start with test mode to isolate issues
