# Fleet Data API - Usage Guide

## Overview

FastAPI backend server for managing fleet CSV data with intelligent caching for trips and optimized routes.

## Features

### 🚀 Smart Caching System

- **Trip Caching**: Trips are automatically cached by vehicle plate number
- **Route Optimization Caching**: Mapbox API responses cached to avoid duplicate calls for same start/end coordinates
- **Persistent Storage**: Caches saved to disk and loaded on server restart
- **Duplicate Detection**: Coordinates rounded to 5 decimal places (~1.1m precision) to detect duplicates

## API Endpoints

### File Upload

**POST `/upload-csv`**

- Upload multiple CSV files
- Files are automatically processed and trips cached by plate number
- Returns upload status and trip count for each file

```bash
curl -X POST "http://localhost:5123/upload-csv" \
  -F "files=@ABA_0048.csv" \
  -F "files=@ABA_0319.csv"
```

### Get All Trips

**GET `/trips`**

- Retrieve all cached trips organized by plate number
- Returns total vehicle count and trip count

```bash
curl "http://localhost:5123/trips"
```

### Get Trips by Plate

**GET `/trips/{plate}`**

- Get trips for a specific vehicle plate number
- Returns 404 if plate not found

```bash
curl "http://localhost:5123/trips/ABA%200048"
```

### Process All Files

**POST `/process-all`**

- Process all CSV files in fleet_data directory
- Updates cache with all trips
- Shows which files were already cached

```bash
curl -X POST "http://localhost:5123/process-all"
```

### Cache Statistics

**GET `/cache/stats`**

- View cache statistics
- Shows: vehicles, total trips, optimized coords cached, cache size

```bash
curl "http://localhost:5123/cache/stats"
```

### List Files

**GET `/files`**

- List all CSV files in fleet_data directory

### Health Check

**GET `/health`**

- Server health check

## Cache Architecture

### Trip Cache (`cache/trips_cache.pkl`)

```python
{
    "ABA 0048": [
        {
            "vehicle_id": "ABA 0048",
            "coords": [[lat1, lon1], [lat2, lon2], ...],
            "fuel_litre": 5.2,
            "fuel_per_km": 0.12,
            "average_speed": 45.3,
            "duration_sec": 1800
        },
        ...
    ],
    ...
}
```

### Optimized Coords Cache (`cache/optimized_coords_cache.pkl`)

```python
{
    "hash_of_coordinates": (
        [[lon1, lat1], [lon2, lat2], ...],  # optimized route
        distance_in_meters                   # total distance
    ),
    ...
}
```

## Running the Server

```bash
# Using Python directly
python index.py

# Using uvicorn with auto-reload
uvicorn index:app --reload --host localhost --port 5123
```

## Interactive Documentation

Once running, visit:

- Swagger UI: http://localhost:5123/docs
- ReDoc: http://localhost:5123/redoc

## Data Flow

1. **Upload CSV** → File saved to `fleet_data/`
2. **Process CSV** → Parse and filter data (EngineStatus=True, GPSLocated=True, Speed>4)
3. **Segment Trips** → Split based on angle threshold and distance
4. **Cache Trips** → Store by plate number in `cache/trips_cache.pkl`
5. **Optimize Routes** → Check cache first, then call Mapbox API if needed
6. **Cache Routes** → Store in `cache/optimized_coords_cache.pkl`

## Performance Benefits

- **Reduced API Calls**: Duplicate coordinate pairs use cached Mapbox responses
- **Fast Trip Retrieval**: O(1) lookup by plate number
- **Persistent Storage**: Caches survive server restarts
- **Memory Efficient**: Uses pickle for compact binary storage
