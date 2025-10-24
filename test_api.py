# Quick Test Script for Fleet Efficiency API

import requests
import json

BASE_URL = "http://localhost:5123"

def test_upload_csv():
    """Test uploading a CSV file with efficiency calculation"""
    print("=" * 60)
    print("TEST 1: Upload CSV with Efficiency Analysis")
    print("=" * 60)
    
    # Replace with your actual CSV file path
    csv_file = "fleet_data/ABA 0048.csv"
    
    with open(csv_file, 'rb') as f:
        files = {'files': f}
        response = requests.post(f"{BASE_URL}/upload-csv?calculate_efficiency=true", files=files)
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Upload successful!")
        print(f"\nFiles uploaded: {data['uploaded']}")
        
        for file_info in data['files']:
            print(f"\n📄 File: {file_info['filename']}")
            print(f"   Plate: {file_info['plate']}")
            print(f"   Trips: {file_info['trips_count']}")
            
            if 'efficiency' in file_info:
                eff = file_info['efficiency']
                print(f"\n   📊 Fleet Efficiency Score: {eff['overall_efficiency_score']}/100")
                print(f"   ✓ Optimized Trips: {eff['optimized_trips']}/{eff['total_trips']} ({eff['optimized_trips_pct']}%)")
                print(f"   💰 Potential Fuel Savings: {eff['total_fuel_savings_litre']}L ({eff['potential_fuel_savings_pct']}%)")
                print(f"   ⏱️  Potential Time Savings: {eff['total_time_savings_hours']}h ({eff['potential_time_savings_pct']}%)")
                print(f"   📏 Total Distance: {eff['total_distance_km']} km")
    else:
        print(f"❌ Upload failed: {response.status_code}")
        print(response.text)

def test_get_trips_by_plate(plate):
    """Test getting trips with efficiency data"""
    print("\n" + "=" * 60)
    print(f"TEST 2: Get Trips for Plate '{plate}'")
    print("=" * 60)
    
    response = requests.get(f"{BASE_URL}/trips/{plate}?include_efficiency=true")
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Retrieved {data['trip_count']} trips")
        
        if 'fleet_efficiency' in data:
            eff = data['fleet_efficiency']
            print(f"\n📊 Fleet Efficiency Summary:")
            print(f"   Overall Score: {eff['overall_efficiency_score']}/100")
            print(f"   Optimized: {eff['optimized_trips']}/{eff['total_trips']} trips")
            print(f"   Fuel Savings Potential: {eff['potential_fuel_savings_pct']}%")
            print(f"   Time Savings Potential: {eff['potential_time_savings_pct']}%")
        
        # Show first 3 trips
        print(f"\n📍 Sample Trips:")
        for i, trip in enumerate(data['trips'][:3], 1):
            print(f"\n   Trip {i}:")
            print(f"      Efficiency Score: {trip['efficiency_score']}/100")
            print(f"      Is Optimized: {'✓' if trip['is_optimized'] else '✗'}")
            print(f"      Fuel Saving: {trip['fuel_saving_pct']}%")
            print(f"      Time Saving: {trip['time_saving_pct']}%")
            print(f"      Distance: {trip['distance_km']} km")
            print(f"      Coordinates: {len(trip['coords'])} points")
            if trip.get('optimized_coords'):
                print(f"      Optimized Route: {len(trip['optimized_coords'])} points")
    else:
        print(f"❌ Request failed: {response.status_code}")
        print(response.text)

def test_cache_stats():
    """Test getting cache statistics"""
    print("\n" + "=" * 60)
    print("TEST 3: Cache Statistics")
    print("=" * 60)
    
    response = requests.get(f"{BASE_URL}/cache/stats")
    
    if response.status_code == 200:
        data = response.json()
        cache = data['cache']
        print(f"✅ Cache Status:")
        print(f"   Vehicles Cached: {cache['vehicles']}")
        print(f"   Total Trips: {cache['total_trips']}")
        print(f"   Optimized Routes Cached: {cache['optimized_coords_cached']}")
        print(f"   Cache Size: {cache['cache_size_mb']:.2f} MB")
    else:
        print(f"❌ Request failed: {response.status_code}")

def calculate_cost_savings(efficiency_data, fuel_price_per_litre=1.50):
    """Calculate potential cost savings"""
    print("\n" + "=" * 60)
    print("💰 COST SAVINGS CALCULATION")
    print("=" * 60)
    
    fuel_savings_litre = efficiency_data['total_fuel_savings_litre']
    cost_savings = fuel_savings_litre * fuel_price_per_litre
    
    print(f"   Fuel Price: ${fuel_price_per_litre}/L")
    print(f"   Potential Fuel Savings: {fuel_savings_litre}L")
    print(f"   💵 Potential Cost Savings: ${cost_savings:.2f}")
    print(f"   ⏱️  Time Savings: {efficiency_data['total_time_savings_hours']:.2f} hours")
    
    # Extrapolate yearly savings (assuming this is monthly data)
    monthly_savings = cost_savings
    yearly_savings = monthly_savings * 12
    print(f"\n   📅 Projected Annual Savings: ${yearly_savings:.2f}")

if __name__ == "__main__":
    print("\n🚛 FLEET EFFICIENCY API TEST SUITE\n")
    
    # Test 1: Upload CSV (uncomment and modify path)
    # test_upload_csv()
    
    # Test 2: Get trips by plate (modify plate number)
    test_get_trips_by_plate("ABA 0048")
    
    # Test 3: Cache statistics
    test_cache_stats()
    
    # Example cost calculation (use actual efficiency data)
    # efficiency_data = {
    #     'total_fuel_savings_litre': 125.5,
    #     'total_time_savings_hours': 5.2
    # }
    # calculate_cost_savings(efficiency_data)
    
    print("\n" + "=" * 60)
    print("✅ Tests completed!")
    print("=" * 60)
