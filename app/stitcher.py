import cv2
import numpy as np
import os
import logging

logger = logging.getLogger("stitcher")
logging.basicConfig(level=logging.INFO)

def read_image_safely(path):
    """Reads image supporting non-ASCII paths and format validation."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Image not found at: {path}")
    # Read using numpy to avoid path encoding issues
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Failed to decode image at: {path}")
    return img

def save_image_safely(img, path):
    """Saves image supporting non-ASCII paths."""
    ext = os.path.splitext(path)[1]
    is_success, buffer = cv2.imencode(ext, img)
    if not is_success:
        raise ValueError(f"Failed to encode image to {ext}")
    buffer.tofile(path)

def stitch_images_opencv(images):
    """
    Attempts to stitch images using OpenCV's built-in Stitcher class.
    """
    # OpenCV 4.x uses Stitcher_create
    stitcher = cv2.Stitcher_create(cv2.Stitcher_PANORAMA)
    status, stitched = stitcher.stitch(images)
    
    if status == cv2.Stitcher_OK:
        logger.info("OpenCV stitching succeeded.")
        return stitched
    else:
        status_msgs = {
            cv2.Stitcher_ERR_NEED_MORE_IMGS: "ERR_NEED_MORE_IMGS (Need more images to find overlap)",
            cv2.Stitcher_ERR_HOMOGRAPHY_EST_FAIL: "ERR_HOMOGRAPHY_EST_FAIL (Homography estimation failed)",
            cv2.Stitcher_ERR_CAMERA_PARAMS_ADJUST_FAIL: "ERR_CAMERA_PARAMS_ADJUST_FAIL (Camera parameter adjustment failed)"
        }
        msg = status_msgs.get(status, f"Unknown error (code {status})")
        logger.warning(f"OpenCV stitching failed: {msg}. Falling back to horizontal concatenation.")
        return None

def fallback_concatenate(images):
    """
    Fallback method to horizontally concatenate images in order.
    Normalizes images to the same height before concatenating.
    """
    logger.info("Executing fallback horizontal concatenation.")
    if not images:
        raise ValueError("No images provided for concatenation.")
        
    # Choose target height based on the first image
    target_h = images[0].shape[0]
    
    resized_images = []
    for idx, img in enumerate(images):
        h, w = img.shape[:2]
        if h != target_h:
            # Resize while keeping aspect ratio or just match height
            new_w = int(w * (target_h / h))
            img_resized = cv2.resize(img, (new_w, target_h), interpolation=cv2.INTER_AREA)
            resized_images.append(img_resized)
        else:
            resized_images.append(img)
            
    # Concatenate images side by side (horizontal is axis=1)
    # Order should be Front (0) -> Right (90) -> Back (180) -> Left (270)
    concatenated = np.concatenate(resized_images, axis=1)
    return concatenated

def stitch_panoramic_view(img_paths, output_path):
    """
    Stitches four directional images into a 360-degree panorama.
    Order of img_paths should represent: [img_0, img_90, img_180, img_270]
    """
    images = []
    for path in img_paths:
        try:
            img = read_image_safely(path)
            images.append(img)
        except Exception as e:
            logger.error(f"Error reading {path}: {str(e)}")
            raise e

    if len(images) != 4:
        raise ValueError(f"Exactly 4 images are required for 360 stitching. Found {len(images)}.")

    # Try OpenCV Stitcher first
    stitched = stitch_images_opencv(images)
    
    # If standard stitcher fails, fall back to concat
    if stitched is None:
        stitched = fallback_concatenate(images)
        
    # Ensure parent directory of output exists
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    save_image_safely(stitched, output_path)
    logger.info(f"Panoramic image successfully saved to {output_path}")
    return output_path
