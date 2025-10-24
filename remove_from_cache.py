"""
Script to remove specific vehicles from the cache.
Usage: python remove_from_cache.py [plate1] [plate2] ...
"""
import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

import data_handle as dh

def remove_plates_from_cache(plates_to_remove: list):
    """
    Remove specific vehicle plates from the cache.
    
    Args:
        plates_to_remove: List of plate numbers to remove
    """
    print("=" * 70)
    print("🗑️  CACHE REMOVAL SCRIPT")
    print("=" * 70)
    
    if not plates_to_remove:
        print("\n❌ No plates specified!")
        print("\nUsage: python remove_from_cache.py [plate1] [plate2] ...")
        print("Example: python remove_from_cache.py 'ABA 1371' 'ABA 1474'")
        return
    
    # Get cache instance
    cache = dh.get_cache()
    
    # Show current cache stats
    print("\n📊 Current Cache Status:")
    stats = dh.get_cache_statistics()
    print(f"   Vehicles: {stats['vehicles']}")
    print(f"   Total Trips: {stats['total_trips']}")
    
    # Check which plates exist
    all_cached = cache.get_all_trips()
    existing_plates = []
    missing_plates = []
    
    for plate in plates_to_remove:
        if plate in all_cached:
            existing_plates.append(plate)
            trip_count = len(all_cached[plate])
            print(f"\n✓ Found '{plate}': {trip_count} trips")
        else:
            missing_plates.append(plate)
            print(f"\n✗ '{plate}' not found in cache")
    
    if not existing_plates:
        print("\n❌ No valid plates found in cache. Nothing to remove.")
        return
    
    # Confirm removal
    print("\n" + "=" * 70)
    print("⚠️  WARNING: This will permanently remove the following from cache:")
    for plate in existing_plates:
        print(f"   - {plate}")
    print("=" * 70)
    
    response = input("\nProceed with removal? (y/n): ")
    
    if response.lower() != 'y':
        print("❌ Cancelled by user")
        return
    
    # Remove plates
    print("\n" + "=" * 70)
    print("🗑️  Removing plates from cache...")
    print("=" * 70)
    
    for plate in existing_plates:
        try:
            # Remove from cache
            if plate in cache.trips_by_plate:
                trip_count = len(cache.trips_by_plate[plate])
                del cache.trips_by_plate[plate]
                print(f"✅ Removed '{plate}' ({trip_count} trips)")
            else:
                print(f"⚠️  '{plate}' not found in trips cache")
        except Exception as e:
            print(f"❌ Error removing '{plate}': {e}")
    
    # Save updated cache
    try:
        cache._save_caches()
        print("\n💾 Cache saved successfully")
    except Exception as e:
        print(f"\n❌ Error saving cache: {e}")
    
    # Show final stats
    print("\n" + "=" * 70)
    print("📊 FINAL CACHE STATUS")
    print("=" * 70)
    
    final_stats = dh.get_cache_statistics()
    print(f"✅ Vehicles: {final_stats['vehicles']} (was {stats['vehicles']})")
    print(f"✅ Total Trips: {final_stats['total_trips']} (was {stats['total_trips']})")
    print(f"✅ Cache Size: {final_stats['cache_size_mb']:.2f} MB (was {stats['cache_size_mb']:.2f} MB)")
    
    trips_removed = stats['total_trips'] - final_stats['total_trips']
    print(f"\n🗑️  Removed: {len(existing_plates)} vehicles, {trips_removed} trips")
    
    if missing_plates:
        print(f"\n⚠️  Not found: {', '.join(missing_plates)}")
    
    print("\n" + "=" * 70)
    print("✅ REMOVAL COMPLETE!")
    print("=" * 70)

def main():
    # Default plates to remove
    default_plates = ["ABA 1371", "ABA 1474"]
    
    # Check if plates provided via command line
    if len(sys.argv) > 1:
        plates_to_remove = sys.argv[1:]
    else:
        plates_to_remove = default_plates
    
    remove_plates_from_cache(plates_to_remove)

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
