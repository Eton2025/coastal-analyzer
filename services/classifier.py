"""Camera photo -> material (plastic / paper / metal / general). No hardware code here.

Three ways to classify, tried in order (config.CLASSIFIER, then CLASSIFIER_FALLBACKS):
  teachable : the team's Teachable Machine model (Export -> TensorFlow -> Keras -> keras_model.h5 + labels.txt
              into the models/ folder). Needs: pip install tensorflow
  llava     : the llava vision model already in Ollama. No training needed, a few seconds per item.
  manual    : no AI, use keypad keys 2-4.
"""
import base64
import os
import time
from typing import Optional

import cv2
import numpy as np
import requests

import config
from schemas import SortResult

_TM = {"model": None, "labels": None, "error": ""}   # Teachable Machine model, loaded once

LLAVA_TIMEOUT_S = 180        # first llava call loads a 4.7 GB model: slow on a MacBook Air
LLAVA_KEEP_ALIVE = "30m"     # keep llava in memory between scans so later scans are fast
CAMERA_WARMUP_S = 1.5        # webcams start dark and need time to adjust exposure


# ---------- helpers ------------------------------------------------------------
def to_bin(label: str) -> Optional[str]:
    """Match any label text to one of our bins, e.g. '0 Plastic bottle' -> 'plastic'."""
    text = label.lower()
    for name in config.BINS:
        if name in text:
            return name
    aliases = {"can": "metal", "tin": "metal", "aluminium": "metal", "aluminum": "metal",
               "bottle": "plastic", "cardboard": "paper", "carton": "paper", "trash": "general"}
    for word, name in aliases.items():
        if word in text and name in config.BINS:
            return name
    return None


def capture(camera_index: int = config.CAMERA_INDEX) -> np.ndarray:
    """Grab one frame from the webcam (BGR). macOS asks for camera permission the first time."""
    cam = cv2.VideoCapture(camera_index)
    try:
        ok, frame = False, None
        start = time.time()
        while time.time() - start < CAMERA_WARMUP_S + 2:   # keep reading while exposure adjusts
            ok, frame = cam.read()
            if ok and frame is not None and time.time() - start > CAMERA_WARMUP_S \
                    and frame.mean() > 25:                  # bright enough -> use this frame
                break
        if not ok or frame is None:
            raise RuntimeError("Camera gave no image. Allow camera access for your terminal/VS Code, "
                               "or try CAMERA_INDEX=1 in .env")
        if frame.mean() <= 25:
            raise RuntimeError("Camera image is too dark. Check the lens isn't covered and the area is lit.")
        return frame
    finally:
        cam.release()


# ---------- teachable machine --------------------------------------------------
def _load_tm():
    if _TM["model"] is not None or _TM["error"]:
        return
    if not (os.path.exists(config.TM_MODEL_PATH) and os.path.exists(config.TM_LABELS_PATH)):
        _TM["error"] = "models/keras_model.h5 or models/labels.txt missing"
        return
    try:
        import tensorflow as tf
        # Teachable Machine exports include a 'groups' setting newer Keras rejects: drop it.
        class DepthwiseConv2DCompat(tf.keras.layers.DepthwiseConv2D):
            def __init__(self, *args, groups=None, **kwargs):
                super().__init__(*args, **kwargs)
        _TM["model"] = tf.keras.models.load_model(
            config.TM_MODEL_PATH, compile=False,
            custom_objects={"DepthwiseConv2D": DepthwiseConv2DCompat})
        with open(config.TM_LABELS_PATH, encoding="utf-8") as f:
            _TM["labels"] = [line.strip() for line in f if line.strip()]
    except Exception as e:
        _TM["error"] = f"could not load Teachable Machine model: {e}"


def _classify_teachable(img: np.ndarray):
    _load_tm()
    if _TM["error"]:
        raise RuntimeError(_TM["error"])
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]                                   # centre square crop, like Teachable Machine
    s = min(h, w)
    rgb = rgb[(h - s) // 2:(h - s) // 2 + s, (w - s) // 2:(w - s) // 2 + s]
    x = cv2.resize(rgb, (224, 224), interpolation=cv2.INTER_AREA).astype(np.float32)
    x = (x / 127.5) - 1.0                                  # Teachable Machine's normalisation
    probs = _TM["model"].predict(x[None, ...], verbose=0)[0]
    i = int(np.argmax(probs))
    return _TM["labels"][i], float(probs[i])


# ---------- llava (Ollama) -----------------------------------------------------
def _classify_llava(img: np.ndarray):
    ok, jpg = cv2.imencode(".jpg", cv2.resize(img, (512, int(512 * img.shape[0] / img.shape[1]))))
    prompt = ("Look at the single item in this photo. Which recycling bin does it belong in? "
              f"Answer with exactly one word from: {', '.join(config.BINS)}.")
    r = requests.post(f"{config.OLLAMA_URL}/api/generate", timeout=LLAVA_TIMEOUT_S, json={
        "model": config.LLAVA_MODEL, "prompt": prompt, "stream": False, "keep_alive": LLAVA_KEEP_ALIVE,
        "images": [base64.b64encode(jpg.tobytes()).decode()],
    })
    r.raise_for_status()
    answer = r.json().get("response", "").strip()
    return answer, (0.75 if to_bin(answer) else 0.0)      # llava gives no score; fixed value if it named a bin


# ---------- public function ----------------------------------------------------
def classify(img: np.ndarray, method: Optional[str] = None) -> SortResult:
    """Try the chosen classifier, then the fallbacks. Always returns a SortResult."""
    chain = [method or config.CLASSIFIER] + config.CLASSIFIER_FALLBACKS
    notes = []
    for name in dict.fromkeys(chain):
        if name == "manual":
            break
        try:
            label, conf = _classify_teachable(img) if name == "teachable" else _classify_llava(img)
            bin_name = to_bin(label)
            if bin_name is None or conf < config.MIN_CONFIDENCE:
                bin_name = config.FALLBACK_BIN                 # unsure -> general waste
            return SortResult(label=label, confidence=round(conf, 2), method=name,
                              bin=bin_name, angle=config.BINS[bin_name], note="; ".join(notes))
        except Exception as e:
            notes.append(f"{name} failed: {e}")
            print(f"[classifier] {name} failed: {e}")
    return SortResult(label="(no AI)", confidence=0.0, method="manual", bin="",
                      angle=config.HOME_ANGLE, note="; ".join(notes) or "manual mode: use keys 2-4")
