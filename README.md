# Aether Maps - 360° Panorama Street View System

A custom, Google Map-like street view system written in Python. It provides a REST API for data collection vehicles to upload coordinates and directional photos, stitches them into 360° panoramas in the background, and offers a beautiful, interactive web-based dashboard to explore the path and street view waypoints.

---

## System Architecture & Features
- **FastAPI Backend**: Handles coordinates data and multithreaded multipart file uploads, scheduling image processing asynchronously.
- **Background Panoramic Stitching Engine**: Utilizes **OpenCV** to align and stitch 4 camera angles (0°, 90°, 180°, 270°) into a 360° panorama. Features a **graceful fallback** that automatically falls back to ordered horizontal concatenation if feature-matching alignment fails.
- **SQLAlchemy (SQLite) Metadata DB**: Stores node data, processing status, error logs, and file paths.
- **Glassmorphism Web Dashboard (GUI)**:
  - **Interactive 2D Path Map**: Visualized with **Leaflet.js** configured with a customized non-geographic Cartesian grid coordinate system to plot vehicle trajectories.
  - **Immersive 360° Street View**: Visualized with WebGL-based **Pannellum** for seamless pan-and-zoom panorama exploration.
  - **Debugging Drawer**: Collapsible panel displaying the 4 raw camera images side-by-side.

---

## Project Structure

```text
├── app/
│   ├── database.py       # SQLite connection and node metadata schema
│   ├── main.py           # FastAPI routes, file storage, background worker configuration
│   ├── stitcher.py       # OpenCV stitcher and concatenation fallback algorithm
│   └── templates/
│       └── index.html    # Entry page for the mapping dashboard GUI
├── experiment/           # Real-world data experiment folder
│   ├── IMG_0.jpg         # Front view (0°)
│   ├── IMG_1.jpg         # Right view (90°)
│   ├── IMG_2.jpg         # Back view (180°)
│   ├── IMG_3.jpg         # Left view (270°)
│   └── wide_angle.py     # Custom collector uploading these local images
├── static/               # Assets served by the backend
│   ├── app.js            # Front-end logic (Leaflet map tracking, Pannellum setup, auto-polling)
│   ├── style.css         # Modern dark-mode styling variables and animations
│   ├── uploads/          # Directory containing raw uploaded images
│   └── panoramas/        # Directory containing stitched output panoramas
├── mock_collector.py     # Simulation script uploading synthetic PIL-generated path nodes
├── requirements.txt      # Python dependencies list
└── venv/                 # Virtual environment folder
```

---

## Getting Started

### 1. Install Dependencies
Ensure you activate your virtual environment first, then run `pip install`:
```bash
# Install requirements
pip install -r requirements.txt
```

### 2. Start the Backend Server
Run Uvicorn to host the application. Depending on which script you want to use to populate data:
- To test with the **default collector (`mock_collector.py`)**, run on port `8000`:
  ```bash
  uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- To test with the **wide-angle experiment (`experiment/wide_angle.py`)**, run on port `8000`:
  ```bash
  uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
  ```

---

## Uploading Data (Populating the Map)

You have two options to simulate or upload data to the map:

### Option A: Synthetic Path Simulator (`mock_collector.py`)
This generates **9 synthetic waypoints** along a path. It automatically creates colored, labeled placeholder images for each angle (Red/Green/Blue/Yellow) and sends them to the backend running on port `8000`.

Run from the root directory:
```bash
python mock_collector.py
```

### Option B: Real Wide-Angle Images (`experiment/wide_angle.py`)
This script uploads the **real physical camera images** (`IMG_0.jpg` to `IMG_3.jpg`) stored inside the `experiment/` folder to a single waypoint at coordinate `(100.0, 50.0)`. It targets the backend running on port `8000`.

To run this:
```bash
# Go to the experiment directory so the script can locate the images locally
cd experiment

# Execute script using root virtualenv python
python wide_angle.py
```

---

## Exploring the Map GUI

1. Open your browser and go to:
   - **`http://127.0.0.1:8000/`** (if backend is running on 8000)
2. **Interactive Elements**:
   - **Interactive Map**: Look at the glowing path and click on any point on the grid.
   - **360° Street View**: Rotate (click and drag) and zoom (mouse wheel) inside the panoramas.
   - **Waypoints List**: Click items in the bottom-left sidebar to navigate directly to that node on the map.
   - **Raw Cam Views**: Expand the bottom drawer to examine the original 4 inputs before stitching.
   - **Auto-polling**: If a waypoint is in `processing` status, the map will automatically update itself once stitching finishes.
