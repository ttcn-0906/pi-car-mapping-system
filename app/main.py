import os
import shutil
import logging
from fastapi import FastAPI, UploadFile, File, Form, Depends, BackgroundTasks, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.database import init_db, get_db, Node
from app.stitcher import stitch_panoramic_view

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

# Initialize database
init_db()

# Create application
app = FastAPI(title="Google Map-Like Panorama System")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directories for saving files
STATIC_DIR = os.path.abspath("./static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")
PANORAMA_DIR = os.path.join(STATIC_DIR, "panoramas")

for directory in [STATIC_DIR, UPLOAD_DIR, PANORAMA_DIR]:
    os.makedirs(directory, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

def process_stitching_task(node_id: int, db_session_factory, img_paths: list, panorama_path: str):
    """
    Background worker task to stitch images and update database.
    We receive a session factory or create a new session to avoid sharing session across threads.
    """
    # Create a fresh database session for the background thread
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        logger.info(f"Starting stitching task for Node ID {node_id}")
        
        # Run the stitcher (which tries OpenCV Stitcher first, then falls back to horizontal concat)
        stitch_panoramic_view(img_paths, panorama_path)
        
        # Update node status in DB
        node = db.query(Node).filter(Node.id == node_id).first()
        if node:
            # We store the relative path for static asset loading in browser
            node.status = "completed"
            node.panorama_path = f"/static/panoramas/{os.path.basename(panorama_path)}"
            db.commit()
            logger.info(f"Node ID {node_id} stitching completed successfully.")
    except Exception as e:
        logger.error(f"Error stitching Node ID {node_id}: {str(e)}")
        node = db.query(Node).filter(Node.id == node_id).first()
        if node:
            node.status = "failed"
            node.error_message = str(e)
            db.commit()
    finally:
        db.close()

@app.post("/api/upload")
def upload_coordinates_and_images(
    background_tasks: BackgroundTasks,
    x: float = Form(...),
    y: float = Form(...),
    img_0: UploadFile = File(...),
    img_90: UploadFile = File(...),
    img_180: UploadFile = File(...),
    img_270: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Endpoint to receive 2D coordinates and 4 directional images.
    Saves metadata to database, saves files, and schedules background stitching.
    """
    try:
        # Create a database record first to get a unique Node ID
        new_node = Node(x=x, y=y, status="processing")
        db.add(new_node)
        db.commit()
        db.refresh(new_node)
        node_id = new_node.id

        # Define storage paths for the 4 raw images
        angles = {
            "0": img_0,
            "90": img_90,
            "180": img_180,
            "270": img_270
        }
        
        saved_paths = []
        for angle, file_obj in angles.items():
            # Keep original extension if possible, default to jpg
            ext = os.path.splitext(file_obj.filename)[1] or ".jpg"
            filename = f"{node_id}_{angle}{ext}"
            file_path = os.path.join(UPLOAD_DIR, filename)
            
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file_obj.file, buffer)
            
            saved_paths.append(file_path)
            
            # Save corresponding path to DB model
            db_attr = f"img_{angle}_path"
            setattr(new_node, db_attr, f"/static/uploads/{filename}")
            
        db.commit()
        
        # Define output panorama path
        panorama_filename = f"{node_id}_panorama.jpg"
        panorama_path = os.path.join(PANORAMA_DIR, panorama_filename)
        
        # Schedule background stitching
        background_tasks.add_task(
            process_stitching_task,
            node_id,
            db,
            saved_paths,
            panorama_path
        )
        
        return {
            "status": "success",
            "message": "Data received. Panorama stitching is processing in the background.",
            "node": {
                "id": node_id,
                "x": x,
                "y": y,
                "status": "processing",
                "panorama_url": None
            }
        }
        
    except Exception as e:
        logger.error(f"Error in upload endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/nodes")
def get_nodes(db: Session = Depends(get_db)):
    """Returns all nodes on the map."""
    nodes = db.query(Node).all()
    result = []
    for n in nodes:
        result.append({
            "id": n.id,
            "x": n.x,
            "y": n.y,
            "status": n.status,
            "panorama_url": n.panorama_path,
            "timestamp": n.timestamp.isoformat() if n.timestamp else None,
            "error_message": n.error_message
        })
    return {"nodes": result}

@app.get("/api/nodes/{node_id}")
def get_node_details(node_id: int, db: Session = Depends(get_db)):
    """Returns detailed information of a specific node."""
    node = db.query(Node).filter(Node.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
        
    return {
        "id": node.id,
        "x": node.x,
        "y": node.y,
        "status": node.status,
        "panorama_url": node.panorama_path,
        "raw_images": {
            "img_0": node.img_0_path,
            "img_90": node.img_90_path,
            "img_180": node.img_180_path,
            "img_270": node.img_270_path
        },
        "timestamp": node.timestamp.isoformat() if node.timestamp else None,
        "error_message": node.error_message
    }

# Serve Frontend GUI
@app.get("/")
def read_root():
    """Serves the front page GUI."""
    html_path = os.path.abspath("./app/templates/index.html")
    if not os.path.exists(html_path):
        # Fallback in case template is not created yet
        return {"message": "Server is running. GUI template is missing."}
    return FileResponse(html_path)
