"""All settings in one place. Values come from .env (see .env.example).

[HW] marks lines that are part of the keypad -> app chain.
"""
import os                                  # read environment variables and build file paths
from dotenv import load_dotenv             # library that reads the .env file

load_dotenv()                              # copy values from .env into the environment

# --- AI provider ---------------------------------------------------------
# "claude" = Anthropic API (costs credits), "ollama" = local model (free),
# "mock" = canned answer (free, no setup — good for UI testing)
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama")       # which AI to use first (default: ollama)
AI_FALLBACKS = ["ollama", "mock"]                      # tried in order if the main provider fails

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "") # Claude API key ("" if not set)
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")  # which Claude model to call
CLAUDE_MAX_TOKENS = 1024                               # max length of Claude's reply

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")  # where the local Ollama server runs
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")   # which local model to use
REQUEST_TIMEOUT_S = 60                                 # give up on Ollama after 60 seconds

# --- Paths ---------------------------------------------------------------
DATA_DIR = "data"                                      # folder with our map data and samples
ZONES_FILE = os.path.join(DATA_DIR, "zones.geojson")   # map polygons (zones + activity layers)
SAMPLES_DIR = os.path.join(DATA_DIR, "samples")        # demo coastline images
OUTPUT_DIR = "outputs"                                 # where overlay images get saved

# --- Map -----------------------------------------------------------------
MAP_CENTER = {"lat": 1.22, "lon": 103.85, "zoom": 10}  # starting view: Singapore Strait

# Activity layers drawn on the map. Colours are [R, G, B, alpha(transparency)].
LAYERS = {
    "conservation": {"label": "Protected zones",         "color": [46, 160, 67, 110]},   # green
    "shipping":     {"label": "Shipping lanes",          "color": [220, 120, 30, 110]},  # orange
    "waste":        {"label": "Waste / runoff hotspots", "color": [150, 60, 170, 130]},  # purple
    "energy":       {"label": "Renewable energy",        "color": [60, 120, 220, 110]},  # blue
}

# How bad it is when two activities share the same water
CONFLICT_RULES = {
    ("conservation", "shipping"): "high",    # ships near reefs/seagrass
    ("conservation", "energy"): "medium",    # energy structures in protected areas
    ("energy", "shipping"): "high",          # energy sites blocking shipping lanes
    ("conservation", "waste"): "high",       # runoff/litter reaching protected habitat
    ("shipping", "waste"): "medium",         # vessel discharge in busy lanes
}

# --- Keypad / keyboard mapping -------------------------------------------
# The ESP32-S3 keypad sends these keys as a normal USB keyboard.
# Change the action names here; buttons in app.py use the same names.
KEYMAP = {                                 # [HW] key the board types -> what the app does
    "1": "scan",                           # [HW] keypad key 1 OR the IR sensor -> scan the item on the slope
    "2": "sort_0",                         # [HW] keypad key 2 -> manually sort into bin 1 (backup if AI is wrong)
    "3": "sort_1",                         # [HW] keypad key 3 -> manually sort into bin 2
    "4": "sort_2",                         # [HW] keypad key 4 -> manually sort into bin 3
    "ArrowLeft": "prev_zone",              # laptop arrow key -> previous map zone
    "ArrowRight": "next_zone",             # laptop arrow key -> next map zone
}

# --- Smart bin ----------------------------------------------------------------
# Bins in order, and the servo angle that tips the slope into each one.
# Tune angles here (no re-flashing needed). Keys 2/3/4 = the first three bins.
BINS = {                                   # [HW] material -> servo angle (degrees)
    "plastic": 30,
    "paper": 70,
    "metal": 110,
    "general": 150,                        # anything unsure or unrecognised goes here
}
FALLBACK_BIN = "general"                   # used when the AI isn't confident
HOME_ANGLE = 90                            # [HW] slope level (must match HOME_ANGLE in smart_bin.ino)
MIN_CONFIDENCE = 0.60                      # below this -> FALLBACK_BIN

# Classifier: "teachable" (team's Teachable Machine Keras export), "llava" (Ollama vision model),
# or "manual" (keys 2-4 only). If the chosen one fails, the next one in CLASSIFIER_FALLBACKS is tried.
CLASSIFIER = os.getenv("CLASSIFIER", "teachable")
CLASSIFIER_FALLBACKS = ["manual"]
TM_MODEL_PATH = os.path.join("models", "keras_model.h5")   # Teachable Machine export -> TensorFlow -> Keras
TM_LABELS_PATH = os.path.join("models", "labels.txt")
LLAVA_MODEL = os.getenv("LLAVA_MODEL", "llava:latest")     # already in your Ollama

CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", "0"))         # 0 = built-in webcam, 1 = external

SERIAL_PORT = os.getenv("SERIAL_PORT", "")                 # [HW] blank = auto-detect the ESP32
SERIAL_BAUD = 115200                                       # [HW] must match CMD.begin() in smart_bin.ino

# --- Image analysis --------------------------------------------------------
MAX_IMAGE_SIDE = 1024                      # shrink big uploads to this size to keep things fast
