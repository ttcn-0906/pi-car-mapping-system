import time
import requests
import io
import os
from PIL import Image, ImageDraw, ImageFont

# Set backend base URL
BASE_URL = "http://127.0.0.1:8000"

def create_synthetic_image(angle_text, color, width=640, height=480):
    """
    Creates a synthetic image with a specific solid background, some lines
    to simulate structural shapes, and a text label indicating the camera angle.
    """
    # Create image
    img = Image.new('RGB', (width, height), color=color)
    draw = ImageDraw.Draw(img)
    
    # Draw simple grid/geometrical lines to simulate perspective features
    draw.line([(0, height//2), (width, height//2)], fill=(255, 255, 255), width=3)
    draw.line([(0, 0), (width, height)], fill=(200, 200, 200), width=1)
    draw.line([(0, height), (width, 0)], fill=(200, 200, 200), width=1)
    
    # Draw text indicating angle
    # We use a simple fallback drawing since custom TTF fonts might not exist on the user system
    txt = f"CAMERA {angle_text}"
    # Draw text box
    draw.rectangle([(width//2 - 120, height//2 - 25), (width//2 + 120, height//2 + 25)], fill=(0, 0, 0))
    # Draw border
    draw.rectangle([(width//2 - 120, height//2 - 25), (width//2 + 120, height//2 + 25)], outline=(255, 255, 255), width=2)
    # Simple draw text (default font)
    draw.text((width//2 - 60, height//2 - 5), txt, fill=(255, 255, 255))
    
    # Save to a bytes buffer
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='JPEG')
    img_bytes.seek(0)
    return img_bytes

def upload_waypoint(x, y, index):
    """
    Generates 4 synthetic directional images and uploads them along with (x, y) coordinates.
    """
    print(f"\n[Collector] Preparing data for Waypoint #{index} at X: {x}, Y: {y}...")
    
    # 1. Generate 4 synthetic images representing camera views
    # Use distinct colors: Red (Front), Green (Right), Blue (Back), Yellow (Left)
    img0 = create_synthetic_image("FRONT 0°", (180, 40, 40))      # Reddish
    img90 = create_synthetic_image("RIGHT 90°", (40, 150, 40))    # Greenish
    img180 = create_synthetic_image("BACK 180°", (40, 40, 180))    # Bluish
    img270 = create_synthetic_image("LEFT 270°", (180, 180, 40))   # Yellowish
    
    # 2. Setup POST request payload
    files = {
        'img_0': ('front.jpg', img0, 'image/jpeg'),
        'img_90': ('right.jpg', img90, 'image/jpeg'),
        'img_180': ('back.jpg', img180, 'image/jpeg'),
        'img_270': ('left.jpg', img270, 'image/jpeg'),
    }
    
    data = {
        'x': float(x),
        'y': float(y)
    }
    
    # 3. Fire the request
    url = f"{BASE_URL}/api/upload"
    try:
        response = requests.post(url, data=data, files=files)
        if response.status_code == 200 or response.status_code == 201 or response.status_code == 202:
            res_json = response.json()
            print(f"[Collector] Success: Node ID {res_json['node']['id']} added. Status: {res_json['node']['status']}")
            return res_json['node']['id']
        else:
            print(f"[Collector] Failed with status code: {response.status_code}. Response: {response.text}")
    except Exception as e:
        print(f"[Collector] Connection error to backend: {str(e)}")
        print("[Collector] Make sure your FastAPI backend is running on port 8000.")
    return None

def run_mock_collector():
    # Define a predefined test path representing a vehicle route (e.g. driving in a grid map)
    # Coordinate units can be arbitrary meters from starting position
    path = [
        (0.0, 0.0),
        (50.0, 20.0),
        (100.0, 50.0),
        (130.0, 100.0),
        (110.0, 160.0),
        (50.0, 190.0),
        (-10.0, 150.0),
        (-30.0, 80.0),
        (-20.0, 10.0)
    ]
    
    print("=== Google Map-like System Mock Data Collector ===")
    print(f"Target backend URL: {BASE_URL}")
    print("Beginning path simulations...")
    
    for idx, (x, y) in enumerate(path, start=1):
        upload_waypoint(x, y, idx)
        time.sleep(2)  # Delay between updates to simulate driving and check status updates in GUI

if __name__ == "__main__":
    run_mock_collector()
