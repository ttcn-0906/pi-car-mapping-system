import time
import requests
import io
import os
from PIL import Image, ImageDraw, ImageFont

# Set backend base URL
BASE_URL = "http://127.0.0.1:8000"

def upload_waypoint(x, y, index):
    """
    Reads 4 directional images from local storage and uploads them along with (x, y) coordinates.
    Expected file format: photo_x{x}_y{y}_[0-3].jpg
    """
    print(f"\n[Collector] Preparing data for Waypoint #{index} at X: {x}, Y: {y}...")
    
    # 0=Front, 1=Right, 2=Back, 3=Left
    file_paths = {
        'img_0': (f"IMG_0.jpg", 'front.jpg'),
        'img_90': (f"IMG_1.jpg", 'right.jpg'),
        'img_180': (f"IMG_2.jpg", 'back.jpg'),
        'img_270': (f"IMG_3.jpg", 'left.jpg'),
    }
    
    files = {}
    opened_files = []
    
    try:
        for key, (local_filename, upload_filename) in file_paths.items():
            if not os.path.exists(local_filename):
                print(f"[Collector] Error: Required image file '{local_filename}' not found.")
                for f in opened_files: f.close()
                return None
            
            f = open(local_filename, 'rb')
            opened_files.append(f)
            files[key] = (upload_filename, f, 'image/jpeg')
        
        data = {
            'x': float(x),
            'y': float(y)
        }
        
        url = f"{BASE_URL}/api/upload"
        
        response = requests.post(url, data=data, files=files)
        if response.status_code in [200, 201, 202]:
            res_json = response.json()
            print(f"[Collector] Success: Node ID {res_json['node']['id']} added. Status: {res_json['node']['status']}")
            return res_json['node']['id']
        else:
            print(f"[Collector] Failed with status code: {response.status_code}. Response: {response.text}")
            
    except Exception as e:
        print(f"[Collector] Connection or I/O error: {str(e)}")
        print("[Collector] Make sure your FastAPI backend is running on port 8000.")
    finally:
        for f in opened_files:
            f.close()
            
    return None

def run_mock_collector():
    path = [
        (100.0, 50.0)
    ]
    
    print("=== Google Map-like System Mock Data Collector ===")
    print(f"Target backend URL: {BASE_URL}")
    print("Beginning path simulations...")
    
    for idx, (x, y) in enumerate(path, start=1):
        upload_waypoint(x, y, idx)
        time.sleep(2)

if __name__ == "__main__":
    run_mock_collector()
