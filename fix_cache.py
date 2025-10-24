"""
Script to fix cache data:
1. Remove optimized routes with unrealistic distance savings (>20km faster)
2. Fix is_optimized flag: false if both savings are positive, true otherwise
"""
import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

import data_handle as dh

def fix_cache_data():
    """Fix all cached trip data"""
    print("=" * 70)
    print("🔧 CACHE DATA FIX SCRIPT")
    print("=" * 70)
    
    cache = dh.get_cache()
    all_trips = cache.get_all_trips()
    
    if not all_trips:
        print("\n❌ No cached data found!")
        return
    
    print(f"\n📊 Found {len(all_trips)} vehicles in cache")
    
    total_trips = sum(len(trips) for trips in all_trips.values())
    print(f"📍 Total trips: {total_trips}")
    
    # Statistics
    removed_optimized_routes = 0
    fixed_is_optimized_flags = 0
    trips_processed = 0
    
    print("\n" + "=" * 70)
    print("🔄 Processing trips...")
    print("=" * 70)
    
    for plate, trips in all_trips.items():
        print(f"\n📦 Processing {plate}: {len(trips)} trips")
        
        for trip in trips:
            trips_processed += 1
            fixed = False
            
            # Check if trip has efficiency data
            if "optimized_coords" not in trip:
                continue
            
            # Problem 1: Remove unrealistic optimized routes (>20km faster)
            if trip.get("optimized_coords") is not None:
                actual_distance = trip.get("distance_km", 0)
                optimized_distance = trip.get("optimized_distance_km", 0)
                
                if actual_distance > 0 and optimized_distance > 0:
                    distance_saved = actual_distance - optimized_distance
                    
                    # If optimized route claims to save more than 20km, it's unrealistic
                    if distance_saved > 20:
                        trip["optimized_coords"] = None
                        trip["efficiency_score"] = 0
                        trip["fuel_saving_pct"] = 0
                        trip["time_saving_pct"] = 0
                        trip["fuel_saving_litre"] = 0
                        trip["time_saving_sec"] = 0
                        trip["is_optimized"] = False
                        trip["optimized_distance_km"] = 0
                        removed_optimized_routes += 1
                        fixed = True
                        continue
            
            # Problem 2: Fix is_optimized flag logic
            # If BOTH fuel_saving_pct and time_saving_pct are POSITIVE (>0),
            # then the trip is NOT optimized (it's inefficient)
            # Otherwise, it IS optimized
            fuel_saving_pct = trip.get("fuel_saving_pct", 0)
            time_saving_pct = trip.get("time_saving_pct", 0)
            
            # Correct logic: if both savings are positive, the trip was inefficient
            should_be_optimized = not (fuel_saving_pct > 0 and time_saving_pct > 0)
            
            if trip.get("is_optimized") != should_be_optimized:
                trip["is_optimized"] = should_be_optimized
                fixed_is_optimized_flags += 1
                fixed = True
            
            if fixed and trips_processed % 100 == 0:
                print(f"   Progress: {trips_processed}/{total_trips} trips ({trips_processed*100//total_trips}%)")
        
        # Update cache for this plate
        cache.set_trips_by_plate(plate, trips)
        print(f"   ✅ Updated cache for {plate}")
    
    # Summary
    print("\n" + "=" * 70)
    print("📊 FIX SUMMARY")
    print("=" * 70)
    print(f"✅ Trips processed: {trips_processed}")
    print(f"🗑️  Removed unrealistic optimized routes: {removed_optimized_routes}")
    print(f"🔧 Fixed is_optimized flags: {fixed_is_optimized_flags}")
    
    # Show cache stats
    print("\n" + "=" * 70)
    print("📊 CACHE STATUS")
    print("=" * 70)
    stats = dh.get_cache_statistics()
    print(f"✅ Vehicles: {stats['vehicles']}")
    print(f"✅ Total Trips: {stats['total_trips']}")
    print(f"✅ Optimized Routes Cached: {stats['optimized_coords_cached']}")
    print(f"✅ Cache Size: {stats['cache_size_mb']:.2f} MB")
    
    # Recalculate fleet efficiency for verification
    print("\n" + "=" * 70)
    print("📊 FLEET-WIDE EFFICIENCY (After Fix)")
    print("=" * 70)
    
    all_trips_updated = cache.get_all_trips()
    all_trips_flat = []
    for plate, trips in all_trips_updated.items():
        all_trips_flat.extend(trips)
    
    if all_trips_flat and "efficiency_score" in all_trips_flat[0]:
        fleet_eff = dh.calculate_fleet_efficiency(all_trips_flat)
        print(f"   Overall Efficiency Score: {fleet_eff['overall_efficiency_score']}/100")
        print(f"   Optimized Trips: {fleet_eff['optimized_trips']}/{fleet_eff['total_trips']} ({fleet_eff['optimized_trips_pct']}%)")
        print(f"   Potential Fuel Savings: {fleet_eff['total_fuel_savings_litre']:.2f}L ({fleet_eff['potential_fuel_savings_pct']:.2f}%)")
        print(f"   Potential Time Savings: {fleet_eff['total_time_savings_hours']:.2f}h ({fleet_eff['potential_time_savings_pct']:.2f}%)")
    
    print("\n" + "=" * 70)
    print("✅ CACHE FIX COMPLETE!")
    print("=" * 70)
    print("\n💡 All changes have been saved to cache.")
    print("   No need to rerun the expensive calculations!")

def main():
    try:
        fix_cache_data()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
