# Cache Population Scripts

Two scripts are available to bulk-process all fleet CSV files and populate the cache.

## 📋 Scripts Overview

### 1. `populate_cache.py` - Interactive Version

**Best for:** Manual processing, first-time setup, monitoring progress

**Features:**

- ✅ Shows current cache status
- ✅ Counts files to be processed
- ✅ Asks for confirmation before processing
- ✅ Displays detailed progress for each file
- ✅ Shows comprehensive summary with efficiency metrics
- ✅ Calculates potential cost savings

**Usage:**

```bash
python populate_cache.py
```

**Example Output:**

```
======================================================================
🚛 FLEET DATA CACHE POPULATION SCRIPT
======================================================================

📁 Found 30 CSV files to process
📂 Location: C:\School\Hackaton Team 2\fleet_data

📊 Current Cache Status:
   Vehicles: 0
   Total Trips: 0
   Optimized Routes Cached: 0
   Cache Size: 0.00 MB

======================================================================
Process all 30 files? This may take a while. (y/n): y

======================================================================
🔄 Processing files...
======================================================================

✅ ABA 0048: 45 trips processed
✅ ABA 0319: 38 trips processed
✅ ABA 0557: 52 trips processed
...

======================================================================
📊 PROCESSING SUMMARY
======================================================================
✅ Successfully processed: 30 files
📦 Already cached: 0 files
❌ Errors: 0 files
📍 Total trips: 1,234

======================================================================
📊 FINAL CACHE STATUS
======================================================================
✅ Vehicles Cached: 30
✅ Total Trips: 1,234
✅ Optimized Routes Cached: 456
✅ Cache Size: 2.45 MB

💡 FLEET-WIDE EFFICIENCY:
   Overall Efficiency Score: 76.8/100
   Optimized Trips: 890/1,234 (72.1%)
   Potential Fuel Savings: 3,250.5L (14.2%)
   Potential Time Savings: 125.3h (10.8%)

💰 POTENTIAL COST SAVINGS:
   @ RM1.50/L: RM4,875.75
   Annual (×12): RM58,509.00

======================================================================
✅ CACHE POPULATION COMPLETE!
======================================================================

💡 You can now use the API to retrieve cached data instantly:
   GET /trips/{plate}?include_efficiency=true
   GET /cache/stats
```

---

### 2. `populate_cache_auto.py` - Automated Version

**Best for:** Quick updates, automation, cron jobs, CI/CD pipelines

**Features:**

- ✅ No prompts or user interaction
- ✅ Processes immediately
- ✅ Concise output
- ✅ Exit codes for automation
- ✅ Fast execution

**Usage:**

```bash
python populate_cache_auto.py
```

**Example Output:**

```
🚛 Processing all fleet data files...

✅ ABA 0048: 45 trips
✅ ABA 0319: 38 trips
✅ ABA 0557: 52 trips
...

✅ Processed 30/30 files, 1234 total trips
📊 Cache: 30 vehicles, 456 routes cached
```

---

## 🎯 When to Use Each Script

### Use `populate_cache.py` when:

- 🏁 **First time setup** - See detailed progress and confirm everything works
- 🔍 **Monitoring** - Need to see detailed efficiency metrics and savings
- 📊 **Reporting** - Want comprehensive statistics for management
- 🐛 **Debugging** - Need to see what's happening step-by-step

### Use `populate_cache_auto.py` when:

- ⚡ **Quick updates** - Just want to refresh the cache quickly
- 🤖 **Automation** - Running in scripts or scheduled tasks
- 🔄 **CI/CD** - Part of deployment pipeline
- 📦 **Batch processing** - Processing multiple times without supervision

---

## 💡 Common Use Cases

### 1. Initial Setup

```bash
# First time - use interactive version
python populate_cache.py
```

### 2. Daily Updates (Manual)

```bash
# Quick refresh
python populate_cache_auto.py
```

### 3. Scheduled Updates (Windows Task Scheduler)

```cmd
# Run every night at 2 AM
python C:\School\Hackaton Team 2\populate_cache_auto.py >> cache_log.txt
```

### 4. Linux Cron Job

```bash
# Add to crontab: Run daily at 2 AM
0 2 * * * cd /path/to/project && python populate_cache_auto.py >> cache_log.txt
```

### 5. Before Starting API Server

```bash
# Ensure cache is populated before starting
python populate_cache_auto.py && python index.py
```

---

## ⚙️ What These Scripts Do

Both scripts perform the same core operations:

1. **Scan** `./fleet_data` folder for CSV files
2. **Read** each CSV file
3. **Filter** data (EngineStatus=True, GPSLocated=True, Speed>4)
4. **Segment** trips based on angle threshold and distance
5. **Calculate** efficiency metrics for each trip
6. **Fetch** optimized routes from Mapbox API
7. **Cache** everything to disk (`cache/` folder)

The difference is in the user experience and output detail.

---

## 📊 Performance Notes

### Processing Time

- **Per file**: ~2-5 seconds (depends on trip count and API calls)
- **30 files**: ~2-5 minutes total
- **API calls**: Cached routes reused, saves time on duplicates

### Cache Size

- **Trips**: ~100-200 KB per vehicle
- **Routes**: ~50 KB per unique route
- **Total**: Typically 2-5 MB for 30 vehicles

### Optimization

- Routes are cached by coordinate hash
- Duplicate routes (within 1.1m) reuse cached data
- Reduces API calls by up to 80%

---

## 🔧 Troubleshooting

### Script Fails to Start

```bash
# Ensure dependencies are installed
pip install -r requirements.txt

# Ensure in correct directory
cd "c:\School\Hackaton Team 2"
```

### "No CSV files found"

```bash
# Check fleet_data folder exists
dir fleet_data\*.csv

# Or create it and add files
mkdir fleet_data
# Copy CSV files to fleet_data/
```

### Mapbox API Errors

```bash
# Check .env file has access_token
cat .env | grep access_token

# Or set environment variable
set access_token=your_mapbox_token_here  # Windows
export access_token=your_mapbox_token_here  # Linux/Mac
```

### Out of Memory

```bash
# Process files in smaller batches
# Manually move 10 files at a time to fleet_data/
# Run script multiple times
```

---

## 🎓 Next Steps

After populating the cache:

1. **Start the API server:**

   ```bash
   python index.py
   ```

2. **Check cache stats:**

   ```bash
   curl http://localhost:5123/cache/stats
   ```

3. **Retrieve fleet efficiency:**

   ```bash
   curl "http://localhost:5123/trips/ABA%200048?include_efficiency=true"
   ```

4. **View all cached data:**
   ```bash
   curl http://localhost:5123/trips
   ```

---

## 📚 Related Documentation

- `API_USAGE.md` - Full API documentation
- `EFFICIENCY_SCORING.md` - How efficiency is calculated
- `QUICK_REFERENCE.md` - Quick command reference
- `IMPLEMENTATION_SUMMARY.md` - Technical details
