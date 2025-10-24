# Fleet Efficiency Scoring System

## Overview

This system analyzes fleet trips and provides efficiency scores based on how well drivers follow optimized routes compared to the routes they actually took.

## How It Works

### 1. Trip Segmentation

When a CSV file is uploaded:

- Data is filtered (EngineStatus=True, GPSLocated=True, Speed>4)
- Trips are segmented based on:
  - Angle threshold (default 195°)
  - Maximum distance (default 400km)
  - Minimum distance (default 1km)

### 2. Route Optimization

For each trip:

- Start, middle, and end coordinates are extracted
- Mapbox Directions API fetches the optimized route
- Results are cached to avoid duplicate API calls
- Duplicate routes (within 1.1m precision) use cached data

### 3. Efficiency Metrics

#### Per Trip Metrics:

```json
{
  "vehicle_id": "ABA 0048",
  "coords": [[lat, lon], ...],              // Actual route taken
  "optimized_coords": [[lat, lon], ...],    // Optimized route
  "fuel_litre": 5.2,                        // Actual fuel used
  "fuel_per_km": 0.12,                      // Fuel consumption rate
  "average_speed": 45.3,                     // Average speed (km/h)
  "duration_sec": 1800,                      // Actual duration
  "distance_km": 75.5,                       // Actual distance
  "optimized_distance_km": 70.2,             // Optimized distance
  "fuel_saving_litre": 0.8,                  // Potential fuel savings
  "time_saving_sec": 240,                    // Potential time savings
  "fuel_saving_pct": 15.38,                  // Fuel savings percentage
  "time_saving_pct": 13.33,                  // Time savings percentage
  "is_optimized": true,                      // Both savings are positive
  "efficiency_score": 84.5                   // Overall trip efficiency (0-100)
}
```

### 4. Efficiency Score Calculation

#### Trip Efficiency Score (0-100):

- **100**: Route is already optimized (both fuel and time savings > 0)
- **< 100**: Route has room for improvement

Formula:

```python
if is_optimized:
    efficiency_score = 100
else:
    fuel_efficiency = max(0, 100 - abs(fuel_saving_pct))
    time_efficiency = max(0, 100 - abs(time_saving_pct))
    efficiency_score = (fuel_efficiency + time_efficiency) / 2
```

#### Fleet Efficiency Score:

Average of all trip efficiency scores for a vehicle.

### 5. Optimization Criteria

A route is considered **optimized** when:

```python
fuel_saving_pct > 0 AND time_saving_pct > 0
```

This means the optimized route would save BOTH fuel AND time compared to the actual route taken.

## API Response Examples

### Upload CSV Response

```json
{
  "success": true,
  "uploaded": 1,
  "failed": 0,
  "files": [
    {
      "filename": "ABA 0048.csv",
      "plate": "ABA 0048",
      "trips_count": 45,
      "efficiency": {
        "overall_efficiency_score": 78.45,
        "total_trips": 45,
        "optimized_trips": 32,
        "optimized_trips_pct": 71.11,
        "total_fuel_savings_litre": 125.5,
        "total_time_savings_hours": 5.2,
        "total_fuel_used_litre": 850.0,
        "total_time_used_hours": 45.5,
        "potential_fuel_savings_pct": 14.76,
        "potential_time_savings_pct": 11.43,
        "total_distance_km": 3500.0
      }
    }
  ]
}
```

### Get Trips by Plate Response

```json
{
  "success": true,
  "plate": "ABA 0048",
  "trip_count": 45,
  "fleet_efficiency": {
    "overall_efficiency_score": 78.45,
    "total_trips": 45,
    "optimized_trips": 32,
    "optimized_trips_pct": 71.11,
    "total_fuel_savings_litre": 125.5,
    "total_time_savings_hours": 5.2,
    "potential_fuel_savings_pct": 14.76,
    "potential_time_savings_pct": 11.43
  },
  "trips": [
    {
      "vehicle_id": "ABA 0048",
      "coords": [[3.1234, 101.6789], ...],
      "optimized_coords": [[3.1234, 101.6789], ...],
      "efficiency_score": 85.2,
      "is_optimized": true,
      "fuel_saving_pct": 12.5,
      "time_saving_pct": 8.3,
      ...
    }
  ]
}
```

## Fleet Efficiency Interpretation

### Efficiency Score Ranges:

- **90-100**: Excellent - Drivers follow near-optimal routes
- **75-89**: Good - Some optimization opportunities exist
- **60-74**: Fair - Significant improvements possible
- **< 60**: Poor - Major route optimization needed

### Key Metrics to Monitor:

1. **Overall Efficiency Score**: Average trip efficiency
2. **Optimized Trips %**: Percentage of trips that are already optimal
3. **Potential Fuel Savings %**: How much fuel could be saved fleet-wide
4. **Potential Time Savings %**: How much time could be saved fleet-wide

## Use Cases

### 1. Driver Performance Analysis

```bash
GET /trips/ABA%200048?include_efficiency=true
```

Shows which drivers are following optimal routes and which need training.

### 2. Fleet-Wide Optimization

```bash
POST /upload-csv
```

Upload all fleet CSVs to get comprehensive efficiency analysis.

### 3. Cost Savings Calculation

```python
total_fuel_savings_litre * fuel_price_per_litre = potential_cost_savings
```

### 4. Route Planning Improvements

Use trips with low efficiency scores to:

- Identify problem routes
- Update driver navigation systems
- Provide driver training on specific routes

## Caching Benefits

### Coordinate Caching:

- Duplicate start/end locations use cached optimized routes
- Reduces API calls by up to 80% for recurring routes
- Saves API costs and improves response time

### Trip Caching:

- Processed trips stored by plate number
- Instant retrieval of efficiency data
- Persistent storage across server restarts

## Performance Tips

1. **Upload CSV files during off-peak hours** - Route optimization API calls take time
2. **Use cached data** - Enable `include_efficiency=true` for instant results
3. **Process in batches** - Upload multiple files at once for parallel processing
4. **Monitor cache size** - Use `/cache/stats` to track storage usage

## Example Workflow

1. **Upload Fleet Data**

   ```bash
   curl -X POST "http://localhost:5123/upload-csv" \
     -F "files=@ABA_0048.csv"
   ```

2. **View Fleet Efficiency**

   ```bash
   curl "http://localhost:5123/trips/ABA%200048?include_efficiency=true"
   ```

3. **Identify Inefficient Trips**

   - Filter trips with `efficiency_score < 70`
   - Review `coords` vs `optimized_coords`
   - Calculate potential savings

4. **Take Action**
   - Update route plans
   - Train drivers on optimal routes
   - Monitor improvements over time
