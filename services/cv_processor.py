"""Image in, numbers out. No AI here — this is the 'specialist' measuring step.
(No hardware code here: images come from uploads or files, not a camera.)

Takes an aerial/satellite image of a coastline, separates water from land,
and measures it. Two simple methods are included so you can compare them
(the workshop lesson: try more than one approach and check the overlay).
"""
import os                                      # build file paths, create folders

import cv2                                     # OpenCV: image processing
import numpy as np                             # fast maths on pixel arrays

import config                                  # image size limit, output folder
from schemas import CVResult                   # the shape we return


def load_image(path: str) -> np.ndarray:
    img = cv2.imread(path)                     # read image file as a pixel array (BGR order)
    if img is None:                            # OpenCV returns None if it can't read it
        raise ValueError(f"Could not read image: {path}")
    return img


def load_image_bytes(data: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)   # decode uploaded bytes
    if img is None:                            # not a valid image
        raise ValueError("Uploaded file is not a readable image")
    return img


def preprocess(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]                       # height and width in pixels
    scale = config.MAX_IMAGE_SIDE / max(h, w)  # how much to shrink so the longest side fits
    if scale < 1:                              # only shrink, never enlarge
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(img, (5, 5), 0)    # slight blur removes noise and speckles


def segment_water_hsv(img: np.ndarray) -> np.ndarray:
    """Water = blue-ish hue, or very dark (deep water / shadow)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)                     # switch to Hue-Saturation-Value colours
    blue = cv2.inRange(hsv, (85, 40, 20), (135, 255, 255))         # white where the pixel is blue-ish
    dark = cv2.inRange(hsv, (0, 0, 0), (180, 255, 45))             # white where the pixel is very dark
    return _clean(cv2.bitwise_or(blue, dark))                      # blue OR dark = water, then tidy up


def segment_water_otsu(img: np.ndarray) -> np.ndarray:
    """Water is usually darker than land: let Otsu pick the threshold."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)                   # colour -> greyscale
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)  # auto split dark/light
    return _clean(mask)                                            # tidy up


METHODS = {"hsv": segment_water_hsv, "otsu": segment_water_otsu}   # names shown in the UI -> functions


def _clean(mask: np.ndarray) -> np.ndarray:
    kernel = np.ones((5, 5), np.uint8)                       # 5x5 "brush"
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)    # remove tiny white specks
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)   # fill tiny black holes


def shoreline_length(mask: np.ndarray) -> int:
    """Boundary pixels between water and land, ignoring the image edges."""
    h, w = mask.shape                                        # mask size
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)  # outlines of water areas
    count = 0                                                # boundary pixel total
    for c in contours:                                       # each outline
        pts = c.reshape(-1, 2)                               # list of (x, y) points
        on_edge = (pts[:, 0] <= 1) | (pts[:, 0] >= w - 2) | (pts[:, 1] <= 1) | (pts[:, 1] >= h - 2)  # on the picture border?
        count += int((~on_edge).sum())                       # count only points NOT on the border
    return count


def make_overlay(img: np.ndarray, mask: np.ndarray, name: str) -> str:
    """Tint water blue and draw the shoreline in yellow — the visual evidence."""
    overlay = img.copy()                                     # don't draw on the original
    overlay[mask > 0] = (0.5 * overlay[mask > 0] + 0.5 * np.array([255, 120, 0])).astype(np.uint8)  # 50% blue tint on water
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)  # water outlines
    cv2.drawContours(overlay, contours, -1, (0, 230, 255), 2)   # draw them in yellow, 2 px thick
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)            # make sure outputs/ exists
    path = os.path.join(config.OUTPUT_DIR, f"{name}_overlay.png")   # e.g. outputs/sample_hsv_overlay.png
    cv2.imwrite(path, overlay)                               # save the picture
    return path                                              # the UI shows this file


def process(img: np.ndarray, method: str = "hsv", name: str = "image") -> CVResult:
    """The ONE function the app calls."""
    img = preprocess(img)                                    # resize + blur
    mask = METHODS[method](img)                              # water mask with the chosen method
    h, w = mask.shape                                        # final size
    return CVResult(                                         # package the measurements
        width=w,
        height=h,
        water_ratio=round(float((mask > 0).mean()), 3),      # fraction of pixels that are water
        shoreline_px=shoreline_length(mask),
        method=method,
        overlay_path=make_overlay(img, mask, f"{name}_{method}"),
    )
