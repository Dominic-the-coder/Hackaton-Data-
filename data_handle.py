import math
import os
import glob
import hashlib
import json
import pandas as pd
import numpy as np
import requests
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, unary_union, substring
from shapely.strtree import STRtree
import h3
from collections import defaultdict, Counter
from geopy.distance import geodesic
from math import radians, sin, cos, sqrt, atan2
from dotenv import load_dotenv
from typing import List, Dict, Tuple, Optional
from pathlib import Path
import pickle
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import time

load_dotenv()

# Configuration
DATA_FOLDER = "./fleet_data"
CACHE_FOLDER = "./cache"
MAX_WORKERS = int(os.environ.get("MAX_WORKERS", "4"))  # Reduced default to 4 threads to avoid rate limits
API_DELAY = float(os.environ.get("API_DELAY", "1"))  # Delay between API calls in seconds (100ms default)
Path(CACHE_FOLDER).mkdir(exist_ok=True)

# Thread-local cache for thread-safe operations
_thread_local = threading.local()

# Rate limiting for API calls
_api_call_lock = threading.Lock()
_last_api_call_time = 0

# ==========================
# Cache Management
# ==========================
class TripCache:
    """Cache manager for trip data and optimized coordinates"""
    
    def __init__(self, cache_dir: str = CACHE_FOLDER):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.trips_cache_file = self.cache_dir / "trips_cache.pkl"
        self.coords_cache_file = self.cache_dir / "optimized_coords_cache.pkl"
        
        # In-memory caches
        self.trips_by_plate: Dict[str, List[Dict]] = {}
        self.optimized_coords_cache: Dict[str, Tuple[List, float]] = {}
        
        # Thread-safe locks for cache operations
        self._trips_lock = threading.Lock()
        self._coords_lock = threading.Lock()
        self._save_lock = threading.Lock()
        
        # Load existing caches
        self._load_caches()
    
    def _load_caches(self):
        """Load cached data from disk"""
        try:
            if self.trips_cache_file.exists():
                with open(self.trips_cache_file, 'rb') as f:
                    self.trips_by_plate = pickle.load(f)
                print(f"Loaded trip cache with {len(self.trips_by_plate)} vehicles")
        except Exception as e:
            print(f"Error loading trips cache: {e}")
            self.trips_by_plate = {}
        
        try:
            if self.coords_cache_file.exists():
                with open(self.coords_cache_file, 'rb') as f:
                    self.optimized_coords_cache = pickle.load(f)
                print(f"Loaded coords cache with {len(self.optimized_coords_cache)} entries")
        except Exception as e:
            print(f"Error loading coords cache: {e}")
            self.optimized_coords_cache = {}
    
    def _save_caches(self):
        """Save caches to disk (thread-safe)"""
        with self._save_lock:
            try:
                with self._trips_lock:
                    trips_copy = dict(self.trips_by_plate)
                with open(self.trips_cache_file, 'wb') as f:
                    pickle.dump(trips_copy, f)
            except Exception as e:
                print(f"Error saving trips cache: {e}")
            
            try:
                with self._coords_lock:
                    coords_copy = dict(self.optimized_coords_cache)
                with open(self.coords_cache_file, 'wb') as f:
                    pickle.dump(coords_copy, f)
            except Exception as e:
                print(f"Error saving coords cache: {e}")
    
    def _generate_coord_key(self, start_lon: float, start_lat: float, 
                           mid_lon: float, mid_lat: float, 
                           end_lon: float, end_lat: float) -> str:
        """Generate unique key for coordinate pair with precision to avoid duplicates"""
        # Round to 5 decimal places (~1.1m precision)
        coords = f"{start_lon:.5f},{start_lat:.5f}|{mid_lon:.5f},{mid_lat:.5f}|{end_lon:.5f},{end_lat:.5f}"
        return hashlib.md5(coords.encode()).hexdigest()
    
    def get_optimized_coords(self, start_lon: float, start_lat: float,
                            mid_lon: float, mid_lat: float,
                            end_lon: float, end_lat: float) -> Optional[Tuple[List, float]]:
        """Get optimized coordinates from cache (thread-safe)"""
        key = self._generate_coord_key(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat)
        with self._coords_lock:
            return self.optimized_coords_cache.get(key)
    
    def set_optimized_coords(self, start_lon: float, start_lat: float,
                            mid_lon: float, mid_lat: float,
                            end_lon: float, end_lat: float,
                            coords: List, distance: float):
        """Cache optimized coordinates (thread-safe)"""
        key = self._generate_coord_key(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat)
        with self._coords_lock:
            self.optimized_coords_cache[key] = (coords, distance)
        self._save_caches()
    
    def get_trips_by_plate(self, plate: str) -> List[Dict]:
        """Get all trips for a specific plate number (thread-safe)"""
        with self._trips_lock:
            return self.trips_by_plate.get(plate, []).copy() if plate in self.trips_by_plate else []
    
    def set_trips_by_plate(self, plate: str, trips: List[Dict]):
        """Cache trips for a specific plate number (thread-safe)"""
        with self._trips_lock:
            self.trips_by_plate[plate] = trips
        self._save_caches()
    
    def get_all_trips(self) -> Dict[str, List[Dict]]:
        """Get all cached trips (thread-safe)"""
        with self._trips_lock:
            return dict(self.trips_by_plate)
    
    def clear_cache(self):
        """Clear all caches (thread-safe)"""
        with self._trips_lock:
            self.trips_by_plate = {}
        with self._coords_lock:
            self.optimized_coords_cache = {}
        self._save_caches()
        print("Cache cleared")
    
    def get_cache_stats(self) -> Dict:
        """Get cache statistics (thread-safe)"""
        with self._trips_lock:
            total_trips = sum(len(trips) for trips in self.trips_by_plate.values())
            vehicles_count = len(self.trips_by_plate)
        
        with self._coords_lock:
            coords_count = len(self.optimized_coords_cache)
        
        return {
            "vehicles": vehicles_count,
            "total_trips": total_trips,
            "optimized_coords_cached": coords_count,
            "cache_size_mb": (
                self.trips_cache_file.stat().st_size / (1024 * 1024) if self.trips_cache_file.exists() else 0
            ) + (
                self.coords_cache_file.stat().st_size / (1024 * 1024) if self.coords_cache_file.exists() else 0
            )
        }

# Global cache instance
_cache_instance = None
_cache_lock = threading.Lock()

def get_cache() -> TripCache:
    """Get or create the global cache instance (thread-safe)"""
    global _cache_instance
    if _cache_instance is None:
        with _cache_lock:
            if _cache_instance is None:
                _cache_instance = TripCache()
    return _cache_instance

# ==========================
# Data Loading
# ==========================
def load_all_data(folder):
    files = glob.glob(f"{folder}/*.csv")
    df_list = []
    for file in files:
        plate = os.path.basename(file).split(".")[0]
        df = pd.read_csv(file)
        df["VehicleID"] = plate
        df = df[(df["EngineStatus"] == True) & (df["GPSLocated"] == True) & (df["Speed"] > 4)]
        df_list.append(df)
    merged = pd.concat(df_list, ignore_index=True)
    merged = merged.sort_values(["VehicleID", "Timestamp"])
    return merged

import folium
from folium import FeatureGroup, LayerControl, Marker, Icon

colors = [
        "red", "blue", "green", "purple", "orange", "darkred", "lightred",
        "beige", "darkblue", "darkgreen", "cadetblue", "darkpurple",
        "pink", "lightblue", "lightgreen", "gray", "black", "lightgray"
    ]

def getOptimizedCoords(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat, use_cache=True):
    """
    Get optimized coordinates from Mapbox API with caching support and rate limiting.
    Checks cache first to avoid duplicate API calls for same start/end coordinates.
    """
    cache = get_cache()
    
    # Check cache first
    if use_cache:
        cached_result = cache.get_optimized_coords(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat)
        if cached_result is not None:
            # print(f"Using cached optimized route")  # Reduced logging
            return cached_result
    
    # Rate limiting: ensure minimum delay between API calls
    global _last_api_call_time
    with _api_call_lock:
        current_time = time.time()
        time_since_last_call = current_time - _last_api_call_time
        if time_since_last_call < API_DELAY:
            time.sleep(API_DELAY - time_since_last_call)
        _last_api_call_time = time.time()
    
    query_params = "?steps=false&geometries=geojson&language=en&overview=simplified&alternatives=false"

    if os.environ.get("annotations"):
        query_params += f"&annotations={os.environ['annotations']}"

    if os.environ.get("max_height"):
        query_params += f"&max_height={os.environ['max_height']}"

    if os.environ.get("max_width"):
        query_params += f"&max_width={os.environ['max_width']}"

    if os.environ.get("max_weight"):
        query_params += f"&max_weight={os.environ['max_weight']}"

    if os.environ.get("access_token"):
        query_params += f"&access_token={os.environ['access_token']}"

    try:
        response = requests.get(
            f"https://api.mapbox.com/directions/v5/mapbox/driving-traffic/{start_lon},{start_lat};{mid_lon},{mid_lat};{end_lon},{end_lat}{query_params}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            # Extract optimized coordinates from the response
            optimized_coords = data["routes"][0]["geometry"]["coordinates"]
            distance = sum(leg['distance'] for leg in data["routes"][0]['legs'])
            
            # Cache the result
            if use_cache:
                cache.set_optimized_coords(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat, optimized_coords, distance)
            
            return optimized_coords, distance
        elif response.status_code == 429:
            print(f"⚠️  Rate limit hit! Waiting 60 seconds...")
            time.sleep(10)
            # Retry once after waiting
            return getOptimizedCoords(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat, use_cache)
        else:
            print(f"Error fetching directions: {response.status_code}")
            return None
    except requests.exceptions.Timeout:
        print(f"⚠️  API timeout - skipping this route")
        return None
    except Exception as e:
        print(f"⚠️  API error: {e}")
        return None
    
def plot_routes_interactive(trips, output_file="routes_map2.html"):
    if not trips:
        print("No trips to plot.")
        return

    # Compute mean coordinate for map center
    all_coords = [coord for trip in trips for coord in trip["coords"]]
    avg_lat = sum(lat for lat, _ in all_coords) / len(all_coords)
    avg_lon = sum(lon for _, lon in all_coords) / len(all_coords)

    # Base map
    m = folium.Map(location=[avg_lat, avg_lon], zoom_start=10, tiles="cartodbpositron")

    carTripAmount = Counter(trip["vehicle_id"] for trip in trips)

    # Create a FeatureGroup per car_id
    car_groups = {}

    i = 0
    for trip in trips[:5]:  # 10 trips only for testing
        i += 1

        car_id = trip["vehicle_id"]
        if car_id not in car_groups:
            car_groups[car_id] = FeatureGroup(name=f"Fleet {car_id}, {carTripAmount[car_id]} trips")
            car_groups[car_id + "_"] = FeatureGroup(name=f"Fleet {car_id} optimized route")

        coords = trip["coords"]

        # Plot the route line

        color = colors[i % len(colors)]
        folium.PolyLine(
            coords,
            color=color,
            weight=3,
            opacity=1,
            tooltip=f"Fleet {car_id} Trip {i}: "
        ).add_to(car_groups[car_id])

        if trip["fuel_litre"] <= 0:
            continue

        #get optimized coords from mapbox
        optimized_coords, optimized_distance_m = getOptimizedCoords(coords[0][1], coords[0][0], coords[len(coords) // 2][1], coords[len(coords) // 2][0], coords[-1][1], coords[-1][0])
        if optimized_coords:
            folium.PolyLine(
                [(lat, lon) for lon, lat in optimized_coords],
                color="black",
                weight=2,
                opacity=0.9,
                dash_array="5, 10",
                tooltip=f"Optimized Fleet {car_id} Trip {i}: "
            ).add_to(car_groups[car_id + "_"])

            expected_fuel = trip["fuel_per_km"] * optimized_distance_m / 1000
            expected_duration = trip["average_speed"] * (optimized_distance_m / 1000)

            fuel_saving_pct = (trip["fuel_litre"] - expected_fuel) / trip["fuel_litre"] * 100
            time_saving_pct = (trip["duration_sec"] - expected_duration) / trip["duration_sec"] * 100

            print(f"Fleet {car_id} trip {i} can save "
              f"{fuel_saving_pct:.1f}% fuel and {time_saving_pct:.1f}% time by taking the optimized route.")



    # Add groups to map
    for g in car_groups.values():
        g.add_to(m)

    # Layer control to toggle cars
    LayerControl(collapsed=False).add_to(m)

    # Save HTML map
    m.save(output_file)
    print(f"Interactive map saved to {output_file}")

# ==========================
# Trip Segmentation
# ==========================

def compute_bearing(p1, p2):
    """Return bearing in degrees from p1 (lat, lon) to p2 (lat, lon)"""
    lat1, lon1 = math.radians(p1[0]), math.radians(p1[1])
    lat2, lon2 = math.radians(p2[0]), math.radians(p2[1])
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1)*math.sin(lat2) - math.sin(lat1)*math.cos(lat2)*math.cos(dlon)
    brng = math.atan2(x, y)
    return ((math.degrees(brng) + 360) % 360)

def calculate_trip_distance(coords: List[Tuple[float, float]]) -> float:
    """Calculate total distance of a trip in kilometers"""
    total_dist = 0.0
    for i in range(1, len(coords)):
        total_dist += geodesic(coords[i-1], coords[i]).km
    return total_dist

def segment_trips_with_fuel(df, min_km=1, max_km=400, angle_threshold=188, use_cache=True):
    """
    Segment trips with fuel consumption data and caching support.
    Results are cached by vehicle ID for quick retrieval.
    """
    cache = get_cache()
    trips = []
    trips_by_vehicle = {}

    i = 0
    for vid, g in df.groupby("VehicleID"):
        i += 1

        g = g.reset_index(drop=True)
        coords = list(zip(g["Latitude"], g["Longitude"]))
        speed = g["Speed"].tolist()
        fuel = g["FuelLevelLitre"].tolist()
        timestamps = pd.to_datetime(g["Timestamp"])
        if len(coords) < 2:
            continue

        current_trip = [coords[0]]

        deltaI = 0
        delta = 0

        total_dist = 0.0
        fuel_used = 0.0
        timeElapsed = 0.0

        indexes = []
        for i in range(1, len(coords)):
            p1, p2 = coords[i - 1], coords[i]
            dist = geodesic(p1, p2).km
            if dist < 0.1:  # ignore sub-100m noise
                continue

            current_trip.append(p2)

            # Compute proper bearing in degrees

            deltaI += 1
            indexes.append(i)
            if deltaI > 2:
                delta += compute_bearing(coords[indexes[-2]], coords[indexes[-1]]) - compute_bearing(coords[indexes[-3]], coords[indexes[-2]])

                if fuel[indexes[-1]] < fuel[indexes[-2]]:
                    fuel_used += fuel[indexes[-2]] - fuel[indexes[-1]]

                addedDistance = geodesic(coords[indexes[-2]], coords[indexes[-1]]).km
                addedTime = (timestamps[indexes[-1]] - timestamps[indexes[-2]]).total_seconds()
                total_dist += addedDistance
                timeElapsed += addedTime

            if math.fabs(delta) > angle_threshold:
                # split trip
                fuel_per_km = fuel_used / total_dist if total_dist > 0 else 0
                average_speed = total_dist / (timeElapsed / 3600) if timeElapsed > 0 else 0

                trips.append({
                    "vehicle_id": vid,
                    "coords": current_trip[:],
                    "fuel_litre": fuel_used,
                    "fuel_per_km": fuel_per_km,
                    "average_speed": average_speed,
                    "duration_sec": timeElapsed,
                    "distance_km": total_dist
                })

                # start new trip from last N points
                N = 5
                current_trip = current_trip[-N:] + [coords[i]] if len(current_trip) >= N else current_trip[:] + [coords[i]]
                fuel_used = 0
                total_dist = 0
                timeElapsed = 0
                delta = 0
                deltaI = 0
                speedRecorded = []

                continue
            # Split if route exceeds max_km
            if total_dist >= max_km:
                fuel_per_km = fuel_used / total_dist if total_dist > 0 else 0
                average_speed = total_dist / (timeElapsed / 3600) if timeElapsed > 0 else 0

                trips.append({
                    "vehicle_id": vid,
                    "coords": current_trip[:],
                    "fuel_litre": fuel_used,
                    "fuel_per_km": fuel_per_km,
                    "average_speed": average_speed,
                    "duration_sec": timeElapsed,
                    "distance_km": total_dist
                })

                N = 5

                current_trip = current_trip[-N:] + [coords[i]] if len(current_trip) >= N else current_trip[:] + [coords[i]]
                fuel_used = 0
                total_dist = 0
                timeElapsed = 0
                delta = 0
                deltaI = 0
                speedRecorded = []

        # add leftover trip if reasonable
        if len(current_trip) > 1 and total_dist >= min_km * 0.5:
            print("Adding leftover trip")
            fuel_per_km = fuel_used / total_dist if total_dist > 0 else 0
            average_speed = total_dist / (timeElapsed / 3600) if timeElapsed > 0 else 0

            trips.append({
                    "vehicle_id": vid,
                    "coords": current_trip[:],
                    "fuel_litre": fuel_used,
                    "fuel_per_km": fuel_per_km,
                    "average_speed": average_speed,
                    "duration_sec": timeElapsed,
                    "distance_km": total_dist
            })
        
        # Cache trips for this vehicle
        vehicle_trips = [t for t in trips if t["vehicle_id"] == vid]
        if use_cache and vehicle_trips:
            cache.set_trips_by_plate(vid, vehicle_trips)
            trips_by_vehicle[vid] = vehicle_trips

    return trips

# ==========================
# Efficiency Calculation
# ==========================
def calculate_trip_efficiency(trip: Dict, fetch_optimized: bool = True) -> Dict:
    """
    Calculate efficiency metrics for a single trip.
    
    Args:
        trip: Trip dictionary with coords, fuel, speed, duration
        fetch_optimized: Whether to fetch optimized route from API
    
    Returns:
        Trip with added efficiency metrics and optimized coordinates
    """
    coords = trip["coords"]
    
    if len(coords) < 3:
        trip["optimized_coords"] = None
        trip["efficiency_score"] = 0
        trip["is_optimized"] = False
        trip["fuel_saving_pct"] = 0
        trip["time_saving_pct"] = 0
        trip["fuel_saving_litre"] = 0
        trip["time_saving_sec"] = 0
        return trip
    
    # Get optimized route
    start_lon, start_lat = coords[0][1], coords[0][0]
    mid_lon, mid_lat = coords[len(coords) // 2][1], coords[len(coords) // 2][0]
    end_lon, end_lat = coords[-1][1], coords[-1][0]
    
    optimized_result = None
    if fetch_optimized and trip["distance_km"] > 10:
        optimized_result = getOptimizedCoords(start_lon, start_lat, mid_lon, mid_lat, end_lon, end_lat, use_cache=True)
    
    if optimized_result is None:
        trip["optimized_coords"] = None
        trip["efficiency_score"] = 0
        trip["is_optimized"] = False
        trip["fuel_saving_pct"] = 0
        trip["time_saving_pct"] = 0
        trip["fuel_saving_litre"] = 0
        trip["time_saving_sec"] = 0
        return trip
    
    optimized_coords, optimized_distance_m = optimized_result
    optimized_distance_km = optimized_distance_m / 1000
    
    # Convert optimized coords to (lat, lon) format
    trip["optimized_coords"] = [(lat, lon) for lon, lat in optimized_coords]
    
    # Calculate expected fuel and time for optimized route
    expected_fuel = trip["fuel_per_km"] * optimized_distance_km
    expected_duration_sec = (optimized_distance_km / trip["average_speed"]) * 3600 if trip["average_speed"] > 0 else trip["duration_sec"]
    
    # Calculate savings
    fuel_saving = trip["fuel_litre"] - expected_fuel
    time_saving = trip["duration_sec"] - expected_duration_sec
    
    fuel_saving_pct = (fuel_saving / trip["fuel_litre"] * 100) if trip["fuel_litre"] > 0 else 0
    time_saving_pct = (time_saving / trip["duration_sec"] * 100) if trip["duration_sec"] > 0 else 0

    # Efficiency should be higher when potential savings are low (i.e. fleet already efficient).
    # Use absolute percentages and combine them (weights adjustable).
    w_fuel, w_time = 0.5, 0.5
    combined_pct = (abs(fuel_saving_pct) * w_fuel + abs(time_saving_pct) * w_time) / (w_fuel + w_time)

    # Map combined potential savings to a 0-100 efficiency score: lower combined_pct -> higher score
    efficiency_score = max(0.0, 100.0 - combined_pct)

    # Consider the trip "optimized" when the combined potential savings are very small (threshold adjustable)
    is_optimized = fuel_saving_pct <= 0 and time_saving_pct <= 0
    
    trip["efficiency_score"] = round(efficiency_score, 2)
    trip["is_optimized"] = is_optimized
    trip["fuel_saving_pct"] = round(fuel_saving_pct, 2)
    trip["time_saving_pct"] = round(time_saving_pct, 2)
    trip["fuel_saving_litre"] = round(fuel_saving, 3)
    trip["time_saving_sec"] = round(time_saving, 2)
    trip["optimized_distance_km"] = round(optimized_distance_km, 2)
    
    return trip

def calculate_trip_efficiency_worker(trip: Dict) -> Dict:
    """
    Worker function for multithreaded efficiency calculation.
    
    Args:
        trip: Trip dictionary
    
    Returns:
        Trip with efficiency metrics
    """
    try:
        return calculate_trip_efficiency(trip, fetch_optimized=True)
    except Exception as e:
        print(f"Error calculating efficiency for trip: {e}")
        # Return trip with default efficiency values
        trip["efficiency_score"] = 0
        trip["is_optimized"] = False
        trip["fuel_saving_pct"] = 0
        trip["time_saving_pct"] = 0
        trip["fuel_saving_litre"] = 0
        trip["time_saving_sec"] = 0
        trip["optimized_coords"] = None
        return trip

def calculate_trips_efficiency_parallel(trips: List[Dict], max_workers: int = None, show_progress: bool = False) -> List[Dict]:
    """
    Calculate efficiency for multiple trips in parallel using threading with rate limiting.
    
    Args:
        trips: List of trips to process
        max_workers: Maximum number of worker threads (default: MAX_WORKERS from config)
        show_progress: Whether to show progress updates
    
    Returns:
        List of trips with efficiency metrics
    """
    if not trips:
        return trips
    
    if max_workers is None:
        max_workers = MAX_WORKERS
    
    total = len(trips)
    processed = 0
    cached = 0
    api_calls = 0
    
    if show_progress:
        print(f"🔄 Calculating efficiency for {total} trips using {max_workers} threads (rate limit: {API_DELAY}s delay)...")
    
    # Use ThreadPoolExecutor for I/O-bound operations (API calls)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_trip = {executor.submit(calculate_trip_efficiency_worker, trip): i 
                         for i, trip in enumerate(trips)}
        
        # Collect results in order
        results = [None] * total
        for future in as_completed(future_to_trip):
            trip_index = future_to_trip[future]
            try:
                results[trip_index] = future.result()
                processed += 1
                
                if show_progress and processed % 5 == 0:
                    print(f"   Progress: {processed}/{total} trips ({processed*100//total}%)")
            except Exception as e:
                print(f"   ⚠️  Error processing trip {trip_index}: {e}")
                results[trip_index] = trips[trip_index]  # Use original trip
    
    if show_progress:
        print(f"✅ Completed: {processed}/{total} trips processed")
    
    return results

def calculate_fleet_efficiency(trips: List[Dict]) -> Dict:
    """
    Calculate overall fleet efficiency based on all trips.
    
    Args:
        trips: List of trips with efficiency metrics
    
    Returns:
        Dictionary with fleet efficiency statistics
    """
    if not trips:
        return {
            "overall_efficiency_score": 0,
            "total_trips": 0,
            "optimized_trips": 0,
            "total_fuel_savings_litre": 0,
            "total_time_savings_hours": 0,
            "total_fuel_used_litre": 0,
            "total_time_used_hours": 0,
            "potential_fuel_savings_pct": 0,
            "potential_time_savings_pct": 0
        }
    
    total_trips = len(trips)
    optimized_trips = sum(1 for t in trips if t.get("is_optimized", False))
    
    total_fuel_used = sum(t.get("fuel_litre", 0) for t in trips)
    total_time_used_sec = sum(t.get("duration_sec", 0) for t in trips)
    
    total_fuel_savings = sum(t.get("fuel_saving_litre", 0) for t in trips)
    total_time_savings_sec = sum(t.get("time_saving_sec", 0) for t in trips)
    
    # Calculate average efficiency score
    avg_efficiency_score = sum(t.get("efficiency_score", 0) for t in trips) / total_trips
    
    # Calculate potential savings percentages
    potential_fuel_savings_pct = (total_fuel_savings / total_fuel_used * 100) if total_fuel_used > 0 else 0
    potential_time_savings_pct = (total_time_savings_sec / total_time_used_sec * 100) if total_time_used_sec > 0 else 0
    
    return {
        "overall_efficiency_score": round(avg_efficiency_score, 2),
        "total_trips": total_trips,
        "optimized_trips": optimized_trips,
        "optimized_trips_pct": round((optimized_trips / total_trips * 100), 2),
        "total_fuel_savings_litre": round(total_fuel_savings, 2),
        "total_time_savings_hours": round(total_time_savings_sec / 3600, 2),
        "total_fuel_used_litre": round(total_fuel_used, 2),
        "total_time_used_hours": round(total_time_used_sec / 3600, 2),
        "potential_fuel_savings_pct": round(potential_fuel_savings_pct, 2),
        "potential_time_savings_pct": round(potential_time_savings_pct, 2),
        "total_distance_km": round(sum(t.get("distance_km", 0) for t in trips), 2)
    }

# ==========================
# API Helper Functions
# ==========================
def process_uploaded_csv(file_path: str, use_cache: bool = True, calculate_efficiency: bool = True) -> Dict:
    """
    Process a single uploaded CSV file and cache trips by plate number.
    
    Args:
        file_path: Path to the CSV file
        use_cache: Whether to use caching
    
    Returns:
        Dictionary with processing results
    """
    try:
        plate = os.path.basename(file_path).split(".")[0]
        cache = get_cache()
        
        # Check if already cached
        if use_cache:
            cached_trips = cache.get_trips_by_plate(plate)
            if cached_trips:
                print(f"Using cached trips for plate {plate}")
                return {
                    "plate": plate,
                    "trips": len(cached_trips),
                    "cached": True
                }
        
        # Process the CSV
        df = pd.read_csv(file_path)
        df["VehicleID"] = plate
        df = df[(df["EngineStatus"] == True) & (df["GPSLocated"] == True) & (df["Speed"] > 4)]
        df = df.sort_values(["VehicleID", "Timestamp"])
        
        if len(df) == 0:
            return {
                "plate": plate,
                "trips": 0,
                "error": "No valid data after filtering"
            }
        
        # Segment trips
        print("Segmenting trips...")
        trips = segment_trips_with_fuel(df, use_cache=use_cache)
        
        # Calculate efficiency for each trip using parallel processing
        if calculate_efficiency:
            print(f"🔄 Calculating efficiency for {plate} ({len(trips)} trips)...")
            trips = calculate_trips_efficiency_parallel(trips, show_progress=False)
            
            # Update cache with efficiency data
            if use_cache:
                cache.set_trips_by_plate(plate, trips)
            
            # Calculate fleet efficiency
            fleet_efficiency = calculate_fleet_efficiency(trips)
            
            return {
                "plate": plate,
                "trips": len(trips),
                "cached": False,
                "efficiency": fleet_efficiency
            }
        
        return {
            "plate": plate,
            "trips": len(trips),
            "cached": False
        }
    except Exception as e:
        return {
            "plate": os.path.basename(file_path).split(".")[0],
            "error": str(e)
        }

def process_all_csv_files(folder: str = DATA_FOLDER, use_cache: bool = True) -> List[Dict]:
    """
    Process all CSV files in the folder and cache trips.
    
    Args:
        folder: Folder containing CSV files
        use_cache: Whether to use caching
    
    Returns:
        List of processing results for each file
    """
    files = glob.glob(f"{folder}/*.csv")
    results = []
    
    for file in files:
        result = process_uploaded_csv(file, use_cache)
        results.append(result)
        print(f"Processed {result['plate']}: {result.get('trips', 0)} trips")
    
    return results

def get_trips_for_plate(plate: str, include_efficiency: bool = False) -> Dict:
    """
    Get cached trips for a specific plate number with optional efficiency calculation.
    
    Args:
        plate: Vehicle plate number
        include_efficiency: Whether to include efficiency metrics
    
    Returns:
        Dictionary with trips and optional fleet efficiency
    """
    cache = get_cache()
    trips = cache.get_trips_by_plate(plate)
    
    if include_efficiency and trips:
        # Ensure all trips have efficiency calculated
        trips_needing_calc = [t for t in trips if "efficiency_score" not in t]
        
        if trips_needing_calc:
            print(f"🔄 Calculating efficiency for {len(trips_needing_calc)} trips...")
            calculated_trips = calculate_trips_efficiency_parallel(
                trips_needing_calc, 
                show_progress=False
            )
            
            # Update the trips list with calculated efficiency
            trip_index = 0
            for i, trip in enumerate(trips):
                if "efficiency_score" not in trip:
                    trips[i] = calculated_trips[trip_index]
                    trip_index += 1
            
            # Update cache with new efficiency data
            cache.set_trips_by_plate(plate, trips)
        
        fleet_efficiency = calculate_fleet_efficiency(trips)
        
        return {
            "plate": plate,
            "trips": trips,
            "trip_count": len(trips),
            "fleet_efficiency": fleet_efficiency
        }
    
    return {
        "plate": plate,
        "trips": trips,
        "trip_count": len(trips)
    }

def get_all_cached_trips() -> Dict[str, List[Dict]]:
    """Get all cached trips organized by plate number"""
    cache = get_cache()
    return cache.get_all_trips()

def clear_trip_cache():
    """Clear all cached trip data"""
    cache = get_cache()
    cache.clear_cache()

def get_cache_statistics() -> Dict:
    """Get cache statistics"""
    cache = get_cache()
    return cache.get_cache_stats()

# ==========================
# Main Execution
# ==========================
def main():
    df = load_all_data(DATA_FOLDER)
    print("Processing trips...")
    trips = segment_trips_with_fuel(df)
        
    plot_routes_interactive(trips)
    print(f"Total trips: {len(trips)}")
    
    # Print cache stats
    cache = get_cache()
    stats = cache.get_cache_stats()
    print(f"\nCache Statistics:")
    print(f"  Vehicles: {stats['vehicles']}")
    print(f"  Total trips: {stats['total_trips']}")
    print(f"  Optimized coords cached: {stats['optimized_coords_cached']}")
    print(f"  Cache size: {stats['cache_size_mb']:.2f} MB")

if __name__ == "__main__":
    results = main()
