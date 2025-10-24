"""
Script to process all fleet CSV files and populate the cache.
This will segment trips, calculate efficiency, and cache everything.
"""
import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

import data_handle as dh

def main():
    print("=" * 70)
    print("🚛 FLEET DATA CACHE POPULATION SCRIPT")
    print("=" * 70)
    
    # Check if fleet_data folder exists
    fleet_folder = Path("./fleet_data")
    if not fleet_folder.exists():
        print("❌ Error: fleet_data folder not found!")
        return
    
    # Count CSV files
    csv_files = list(fleet_folder.glob("*.csv"))
    if not csv_files:
        print("❌ No CSV files found in fleet_data folder!")
        return
    
    print(f"\n📁 Found {len(csv_files)} CSV files to process")
    print(f"📂 Location: {fleet_folder.absolute()}\n")
    
    # Show current cache stats
    print("📊 Current Cache Status:")
    try:
        cache_stats = dh.get_cache_statistics()
        print(f"   Vehicles: {cache_stats['vehicles']}")
        print(f"   Total Trips: {cache_stats['total_trips']}")
        print(f"   Optimized Routes Cached: {cache_stats['optimized_coords_cached']}")
        print(f"   Cache Size: {cache_stats['cache_size_mb']:.2f} MB")
    except Exception as e:
        print(f"   No existing cache found")
    
    # Ask for confirmation
    print("\n" + "=" * 70)
    response = input(f"Process all {len(csv_files)} files? This may take a while. (y/n): ")
    
    if response.lower() != 'y':
        print("❌ Cancelled by user")
        return
    
    print("\n" + "=" * 70)
    print("🔄 Processing files...")
    print("=" * 70 + "\n")
    
    # Process all files
    results = dh.process_all_csv_files(folder="./fleet_data", use_cache=True)
    
    # Display results
    success_count = 0
    cached_count = 0
    error_count = 0
    total_trips = 0
    
    for result in results:
        plate = result.get("plate", "Unknown")
        trips = result.get("trips", 0)
        cached = result.get("cached", False)
        error = result.get("error")
        
        if error:
            print(f"❌ {plate}: {error}")
            error_count += 1
        elif cached:
            print(f"📦 {plate}: {trips} trips (already cached)")
            cached_count += 1
            total_trips += trips
        else:
            print(f"✅ {plate}: {trips} trips processed")
            success_count += 1
            total_trips += trips
    
    # Summary
    print("\n" + "=" * 70)
    print("📊 PROCESSING SUMMARY")
    print("=" * 70)
    print(f"✅ Successfully processed: {success_count} files")
    print(f"📦 Already cached: {cached_count} files")
    print(f"❌ Errors: {error_count} files")
    print(f"📍 Total trips: {total_trips}")
    
    # Show final cache stats
    print("\n" + "=" * 70)
    print("📊 FINAL CACHE STATUS")
    print("=" * 70)
    try:
        cache_stats = dh.get_cache_statistics()
        print(f"✅ Vehicles Cached: {cache_stats['vehicles']}")
        print(f"✅ Total Trips: {cache_stats['total_trips']}")
        print(f"✅ Optimized Routes Cached: {cache_stats['optimized_coords_cached']}")
        print(f"✅ Cache Size: {cache_stats['cache_size_mb']:.2f} MB")
        
        # Show potential savings if efficiency was calculated
        all_trips = dh.get_all_cached_trips()
        if all_trips:
            # Calculate fleet-wide efficiency
            all_trips_flat = []
            for plate, trips in all_trips.items():
                all_trips_flat.extend(trips)
            
            # Check if trips have efficiency data
            if all_trips_flat and "efficiency_score" in all_trips_flat[0]:
                fleet_eff = dh.calculate_fleet_efficiency(all_trips_flat)
                print(f"\n💡 FLEET-WIDE EFFICIENCY:")
                print(f"   Overall Efficiency Score: {fleet_eff['overall_efficiency_score']}/100")
                print(f"   Optimized Trips: {fleet_eff['optimized_trips']}/{fleet_eff['total_trips']} ({fleet_eff['optimized_trips_pct']}%)")
                print(f"   Potential Fuel Savings: {fleet_eff['total_fuel_savings_litre']:.2f}L ({fleet_eff['potential_fuel_savings_pct']:.2f}%)")
                print(f"   Potential Time Savings: {fleet_eff['total_time_savings_hours']:.2f}h ({fleet_eff['potential_time_savings_pct']:.2f}%)")
                
                # Cost calculation
                fuel_price = 1.50  # RM per litre (adjust as needed)
                cost_savings = fleet_eff['total_fuel_savings_litre'] * fuel_price
                print(f"\n💰 POTENTIAL COST SAVINGS:")
                print(f"   @ RM{fuel_price:.2f}/L: RM{cost_savings:.2f}")
                print(f"   Annual (×12): RM{cost_savings * 12:.2f}")
            
    except Exception as e:
        print(f"❌ Error getting cache stats: {e}")
    
    print("\n" + "=" * 70)
    print("✅ CACHE POPULATION COMPLETE!")
    print("=" * 70)
    print("\n💡 You can now use the API to retrieve cached data instantly:")
    print("   GET /trips/{plate}?include_efficiency=true")
    print("   GET /cache/stats")
    print("\n")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n❌ Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
