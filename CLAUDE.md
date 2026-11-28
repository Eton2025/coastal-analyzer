# Smart Coastal Bin + Coastal MSP Planner — What the Hack SUTD, Green Intelligence track

Brief: "How might we rethink the way we consume, manage and utilise our everyday resources
to minimise waste, reduce environmental impact and create more sustainable communities?"

Our answer: treat the coast as a shared community resource. Map protected zones, shipping
lanes, waste/runoff hotspots and energy sites; measure where they clash; use AI to suggest
actions that cut waste and environmental impact.
Judging: innovation, scalability & feasibility, presentation & pitch (5 pts each).
Booth pitch: 7 min max incl. Q&A. Submission cut-off: Devpost, Sunday 12pm.

## Stack
Python 3.11, Streamlit (UI + pydeck map), OpenCV, Pydantic. No new frameworks.

## Layout
- app.py — Streamlit UI only: layout, buttons, session state. No analysis logic.
- config.py — every setting (providers, layers, conflict rules, KEYMAP).
- schemas.py — Pydantic models passed between services and UI.
- services/msp_analyzer.py — zone coverage + conflicts from data/zones.geojson.
- services/cv_processor.py — water/shoreline measurement from images (no AI).
- services/ai_service.py — ALL LLM calls. Providers: claude | ollama | mock, with fallbacks.
- services/classifier.py — webcam photo -> material (Teachable Machine Keras / llava / manual).
- services/serial_link.py — sends servo angles to the ESP32 ("A30\n"); simulated if no board.
- firmware/smart_bin/smart_bin.ino — ESP32: keypad + IR sensor as keyboard, servo via serial. MAIN sketch.
- ui/keyboard.py — JS bridge: keypad keys 1-4 toggle protected/shipping/waste layers and
  run AI insights; laptop arrow keys switch zones. Buttons are labelled "[1] ...", "[←] ...".
- ui/map_view.py — pydeck layers.
- firmware/keypad_hid — old keypad-only sketch (backup).

## Rules
- Numbers come from services; the LLM only interprets them. Never let the LLM measure.
- LLM output must be JSON validated by schemas.AIAnalysis.
- Any new interaction must get a button with a "[key] Label" and an entry in config.KEYMAP,
  so the physical keypad can trigger it. Keep the 4-key layout working.
- Test with AI_PROVIDER=mock or ollama; only use claude for final checks/demo.
- data/zones.geojson is SAMPLE data. Label it as such in the UI until replaced with real data.
- Keep code simple and readable (student hackathon style). No extra abstraction layers.
- Never commit .env; add new env vars to .env.example.
- Demo-first: a working end-to-end flow beats extra features.
