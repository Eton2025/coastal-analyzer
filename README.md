# ♻️ Smart Coastal Bin + Coastal MSP Planner

**Problem:** Singapore's coast is a shared resource used by shipping, protected habitats and
new energy sites, while waste and runoff from land keep reaching the sea. Planners can't
easily see where these pressures pile up.
**Solution:** an interactive map that measures where protected zones, shipping lanes,
waste/runoff hotspots and energy sites overlap, analyses coastline images, and uses AI to
suggest actions that cut waste and environmental impact. It can be driven by a 4-key
physical keypad. *(What the Hack SUTD — Green Intelligence track)*

## Demo
_(add a screenshot / GIF here)_

## How it works
1. **Measure:** `msp_analyzer` computes how much of each zone is covered by each activity and
   where they overlap. `cv_processor` measures water and shoreline in coastline images.
2. **Explain:** `ai_service` sends only those numbers to an LLM (Claude, or local Ollama) and
   gets back a structured risk summary + recommendations.
3. **Explore:** Streamlit map and dashboard, controlled by mouse, keyboard or the ESP32-S3 keypad.

## Run it
```bash
python -m venv venv && source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                # then edit it
streamlit run app.py
```
No API key? Set `AI_PROVIDER=mock` (instant, fake answers) or install Ollama and run
`ollama pull llama3.1`.

## Smart bin
A camera identifies each item's material, and a servo tilts the slope to drop it into the right bin.

| Input | Action |
|---|---|
| IR sensor (item placed) or key `1` | Scan item: photo → AI → tilt to that bin |
| Keys `2` / `3` / `4` | Manual sort into plastic / paper / metal (backup) |
| `←` / `→` (laptop) | Switch zones on the map tab |

Classifier (sidebar or `CLASSIFIER` in `.env`): `teachable` (put the Teachable Machine Keras export in
`models/`, needs `pip install tensorflow`), `llava` (Ollama vision model), or `manual`.
Bin angles: `config.BINS`. Wiring and flashing: see `HARDWARE.md`.

## Data
`data/zones.geojson` is **sample, fictional data** for the demo. Replace it with real layers
(e.g. from official marine/coastal datasets) using the same `kind` property:
`zone`, `conservation`, `shipping`, `waste`, `energy`.

## Limitations
- Overlap is estimated with a sample-point grid, not exact geometry.
- Water detection is colour/brightness-based. Tide, season, cloud and resolution change the
  result, so a change in water coverage is not by itself proof of erosion.

## Team
_(names)_
