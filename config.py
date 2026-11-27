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
    "1": "toggle_conservation",            # [HW] keypad key 1 -> show/hide protected zones
    "2": "toggle_shipping",                # [HW] keypad key 2 -> show/hide shipping lanes
    "3": "toggle_waste",                   # [HW] keypad key 3 -> show/hide waste/runoff hotspots
    "4": "analyze",                        # [HW] keypad key 4 -> run AI insights
    "ArrowLeft": "prev_zone",              # laptop arrow key (not on the keypad) -> previous zone
    "ArrowRight": "next_zone",             # laptop arrow key (not on the keypad) -> next zone
}

# --- Image analysis --------------------------------------------------------
MAX_IMAGE_SIDE = 1024                      # shrink big uploads to this size to keep things fast
