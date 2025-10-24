# 🚛 Fleet Efficiency API - Quick Reference

## Start Server

```bash
python index.py
# Server runs on http://localhost:5123
# API docs: http://localhost:5123/docs
```

## � Populate Cache (Bulk Processing)

### Interactive Script (with prompts)

```bash
python populate_cache.py
```

- Shows current cache status
- Asks for confirmation
- Displays detailed progress
- Shows fleet-wide efficiency and savings

### Automated Script (no prompts)

```bash
python populate_cache_auto.py
```

- Processes all files immediately
- Quick summary output
- Perfect for automation/cron jobs

## �📤 Upload Fleet CSV

### Basic Upload

```bash
curl -X POST "http://localhost:5123/upload-csv" \
  -F "files=@fleet_data/ABA_0048.csv"
```

### Upload Multiple Files

```bash
curl -X POST "http://localhost:5123/upload-csv" \
  -F "files=@fleet_data/ABA_0048.csv" \
  -F "files=@fleet_data/ABA_0319.csv" \
  -F "files=@fleet_data/ABA_0557.csv"
```

### Response Includes:

- ✅ Trip count per vehicle
- ✅ Overall efficiency score (0-100)
- ✅ Optimized vs actual trips
- ✅ Potential fuel savings (litres & %)
- ✅ Potential time savings (hours & %)
- ✅ Trip coordinates (actual)
- ✅ Optimized coordinates (from API)

## 📊 Get Fleet Efficiency

### Get Trips with Full Efficiency Data

```bash
curl "http://localhost:5123/trips/ABA%200048?include_efficiency=true"
```

### Response Includes for Each Trip:

```json
{
  "coords": [[lat, lon], ...],           // Actual route
  "optimized_coords": [[lat, lon], ...], // Optimal route
  "efficiency_score": 85.2,               // 0-100
  "is_optimized": true,                   // Both savings > 0
  "fuel_saving_pct": 12.5,               // % fuel saved
  "time_saving_pct": 8.3,                // % time saved
  "fuel_saving_litre": 0.65,             // Litres saved
  "time_saving_sec": 149.4,              // Seconds saved
  "distance_km": 75.5,                   // Actual distance
  "optimized_distance_km": 70.2          // Optimal distance
}
```

### Fleet Summary Includes:

```json
{
  "overall_efficiency_score": 78.45, // Average of all trips
  "total_trips": 45,
  "optimized_trips": 32, // Already optimal
  "optimized_trips_pct": 71.11,
  "potential_fuel_savings_pct": 14.76, // How much could be saved
  "potential_time_savings_pct": 11.43,
  "total_fuel_savings_litre": 125.5,
  "total_time_savings_hours": 5.2
}
```

## 🎯 Key Metrics Explained

### Efficiency Score (0-100)

- **100**: Route is already optimal
- **90-99**: Excellent efficiency
- **75-89**: Good efficiency
- **60-74**: Fair, room for improvement
- **<60**: Poor, needs optimization

### Is Optimized Flag

✅ **True**: Both fuel AND time savings are positive
❌ **False**: Route could be improved

### Savings Calculations

```
Fuel Savings = Actual Fuel - Expected Fuel (on optimal route)
Time Savings = Actual Time - Expected Time (on optimal route)
Cost Savings = Fuel Savings × Fuel Price per Litre
```

## 🗄️ Cache Management

### View Cache Stats

```bash
curl "http://localhost:5123/cache/stats"
```

### Clear Cache

```bash
curl -X DELETE "http://localhost:5123/cache/clear"
```

## 📋 File Management

### List All CSV Files

```bash
curl "http://localhost:5123/files"
```

### Delete Specific File

```bash
curl -X DELETE "http://localhost:5123/files/ABA_0048.csv"
```

## 🔍 Common Use Cases

### 1. Identify Worst Performing Fleet

```python
# Get all fleets, sort by efficiency_score (lowest first)
# Focus training/improvements on lowest scorers
```

### 2. Calculate Monthly Savings

```python
potential_savings = fuel_savings_litre * fuel_price
monthly_cost_reduction = potential_savings
annual_savings = monthly_cost_reduction * 12
```

### 3. Driver Performance Report

```python
# For each fleet:
# - Get efficiency score
# - Count optimized vs non-optimized trips
# - Calculate potential savings
# - Rank drivers
```

### 4. Route Optimization Priority

```python
# Find trips where:
# - efficiency_score < 70
# - fuel_saving_pct > 20
# These are the "quick wins" for optimization
```

## ⚡ Performance Tips

1. **Caching is Automatic**: Duplicate routes reuse cached data
2. **Batch Uploads**: Upload multiple CSVs at once
3. **Use include_efficiency=true**: Get cached results instantly
4. **Monitor Cache Size**: Check `/cache/stats` periodically

## 🐛 Troubleshooting

### No Efficiency Data?

- Check Mapbox API key in `.env` file
- Ensure `access_token` environment variable is set
- Verify trips have valid coordinates

### Low Efficiency Scores?

- Normal! Most real-world routes aren't optimal
- Use scores to identify improvement opportunities
- Focus on trips with < 70 efficiency score

### API Slow?

- First upload takes time (Mapbox API calls)
- Subsequent requests are fast (cached)
- Consider processing during off-peak hours

## 📚 Documentation Files

- `API_USAGE.md` - Full API documentation
- `EFFICIENCY_SCORING.md` - Detailed scoring system
- `IMPLEMENTATION_SUMMARY.md` - Technical overview
- `test_api.py` - Test examples

## 🎯 Success Metrics

Track these over time:

- ✅ Overall efficiency score improvement
- ✅ % of optimized trips increase
- ✅ Fuel cost reduction
- ✅ Time savings achieved
- ✅ Driver performance trends
