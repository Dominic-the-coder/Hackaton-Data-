from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List
import pandas as pd
from pathlib import Path
import data_handle as dh

app = FastAPI(title="Fleet Data API", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directory for uploaded files
UPLOAD_DIR = Path("fleet_data")
UPLOAD_DIR.mkdir(exist_ok=True)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Fleet Data API",
        "version": "1.0.0",
        "endpoints": {
            "upload": "/upload-csv",
            "files": "/files",
            "trips": "/trips",
            "trips_by_plate": "/trips/{plate}",
            "fleet_efficiency": "/fleet/{plate}/efficiency",
            "process_all": "/process-all",
            "cache_stats": "/cache/stats",
            "cache_clear": "/cache/clear",
            "health": "/health"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.post("/upload-csv")
async def upload_csv_files(files: List[UploadFile] = File(...), calculate_efficiency: bool = True):
    """
    Upload multiple CSV files and process with efficiency analysis.
    
    Args:
        files: List of CSV files to upload
        calculate_efficiency: Whether to calculate trip efficiency (default: True)
        
    Returns:
        Dictionary with upload status, trip details, and efficiency scores
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")
    
    uploaded_files = []
    failed_files = []
    
    for file in files:
        # Validate file extension
        if not file.filename.endswith('.csv'):
            failed_files.append({
                "filename": file.filename,
                "reason": "Not a CSV file"
            })
            continue
        
        try:
            # Read and validate CSV content
            contents = await file.read()
            
            # Try to parse as CSV to validate
            try:
                df = pd.read_csv(pd.io.common.BytesIO(contents))
                if df.empty:
                    failed_files.append({
                        "filename": file.filename,
                        "reason": "CSV file is empty"
                    })
                    continue
            except Exception as e:
                failed_files.append({
                    "filename": file.filename,
                    "reason": f"Invalid CSV format: {str(e)}"
                })
                continue
            
            # Save file to disk
            file_path = UPLOAD_DIR / file.filename
            with open(file_path, "wb") as f:
                f.write(contents)
            
            # Process and cache the CSV file with efficiency calculation
            process_result = dh.process_uploaded_csv(
                str(file_path), 
                use_cache=True, 
                calculate_efficiency=calculate_efficiency
            )
            
            file_result = {
                "filename": file.filename,
                "size": len(contents),
                "rows": len(df),
                "columns": len(df.columns),
                "path": str(file_path),
                "trips_count": process_result.get("trips", 0),
                "plate": process_result.get("plate")
            }
            
            # Add efficiency data if calculated
            if calculate_efficiency and "efficiency" in process_result:
                file_result["efficiency"] = process_result["efficiency"]
            
            uploaded_files.append(file_result)
            
        except Exception as e:
            failed_files.append({
                "filename": file.filename,
                "reason": f"Upload error: {str(e)}"
            })
    
    return {
        "success": True,
        "uploaded": len(uploaded_files),
        "failed": len(failed_files),
        "files": uploaded_files,
        "errors": failed_files if failed_files else None
    }


@app.get("/files")
async def list_files():
    """
    List all CSV files in the fleet_data directory.
    
    Returns:
        List of CSV files with metadata
    """
    files = []
    
    if not UPLOAD_DIR.exists():
        return {"files": []}
    
    for file_path in UPLOAD_DIR.glob("*.csv"):
        try:
            df = pd.read_csv(file_path)
            files.append(file_path.name)
        except Exception as e:
            files.append({
                "filename": file_path.name,
                "error": str(e)
            })
    
    return {
        "total": len(files),
        "files": files
    }

@app.get("/trips")
async def get_all_trips():
    """
    Get all cached trips organized by plate number.
    
    Returns:
        Dictionary with all cached trips
    """
    try:
        all_trips = dh.get_all_cached_trips()
        total_trips = sum(len(trips) for trips in all_trips.values())
        
        return {
            "success": True,
            "vehicles": len(all_trips),
            "total_trips": total_trips,
            "plates": list(all_trips.keys())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving trips: {str(e)}")


@app.get("/trips/{plate}")
async def get_trips_by_plate(plate: str, include_efficiency: bool = True):
    """
    Get cached trips for a specific plate number with efficiency metrics.
    
    Args:
        plate: Vehicle plate number
        include_efficiency: Whether to include efficiency calculations
        
    Returns:
        Trips with coordinates, optimized routes, and efficiency scores
    """
    try:
        result = dh.get_trips_for_plate(plate, include_efficiency=include_efficiency)
        
        if not result["trips"]:
            raise HTTPException(status_code=404, detail=f"No trips found for plate '{plate}'")
        
        return {
            "success": True,
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving trips: {str(e)}")


@app.post("/process-all")
async def process_all_files():
    """
    Process all CSV files in the fleet_data directory and cache trips.
    
    Returns:
        Processing results for all files
    """
    try:
        results = dh.process_all_csv_files(use_cache=True)
        
        total_trips = sum(r.get("trips", 0) for r in results)
        cached_count = sum(1 for r in results if r.get("cached", False))
        
        return {
            "success": True,
            "files_processed": len(results),
            "cached_files": cached_count,
            "total_trips": total_trips,
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing files: {str(e)}")


@app.get("/cache/stats")
async def get_cache_stats():
    """
    Get cache statistics.
    
    Returns:
        Cache statistics including size and entry counts
    """
    try:
        stats = dh.get_cache_statistics()
        return {
            "success": True,
            "cache": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving cache stats: {str(e)}")


@app.delete("/cache/clear")
async def clear_cache():
    """
    Clear all cached data.
    
    Returns:
        Confirmation of cache clearing
    """
    try:
        dh.clear_trip_cache()
        return {
            "success": True,
            "message": "Cache cleared successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error clearing cache: {str(e)}")


@app.delete("/files/{filename}")
async def delete_file(filename: str):
    """
    Delete a specific CSV file.
    
    Args:
        filename: Name of the file to delete
        
    Returns:
        Deletion status
    """
    file_path = UPLOAD_DIR / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File '{filename}' not found")
    
    if not filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Can only delete CSV files")
    
    try:
        file_path.unlink()
        return {
            "success": True,
            "message": f"File '{filename}' deleted successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting file: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="localhost", port=5123)