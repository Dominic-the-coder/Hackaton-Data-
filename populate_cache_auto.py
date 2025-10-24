"""
Automated script to process all fleet CSV files and populate the cache (no prompts).
Run with: python populate_cache_auto.py
"""
import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

import data_handle as dh

def main():
    print("🚛 Processing all fleet data files...\n")
    
    # Process all files
    results = dh.process_all_csv_files(folder="./fleet_data", use_cache=True)
    
    # Display results
    for result in results:
        plate = result.get("plate", "Unknown")
        trips = result.get("trips", 0)
        error = result.get("error")
        
        if error:
            print(f"❌ {plate}: {error}")
        else:
            print(f"✅ {plate}: {trips} trips")
    
    # Summary
    total_trips = sum(r.get("trips", 0) for r in results)
    success_count = sum(1 for r in results if not r.get("error"))
    
    print(f"\n✅ Processed {success_count}/{len(results)} files, {total_trips} total trips")
    
    # Show cache stats
    stats = dh.get_cache_statistics()
    print(f"📊 Cache: {stats['vehicles']} vehicles, {stats['optimized_coords_cached']} routes cached")

if __name__ == "__main__":
    main()
