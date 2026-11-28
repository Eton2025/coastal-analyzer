"""Smart Coastal Bin + Coastal MSP Planner — Streamlit app.  Run:  streamlit run app.py

Keypad / IR sensor:  1 = scan item   2 / 3 / 4 = manual sort into plastic / paper / metal
Laptop:  ← / → switch map zones.   Edit config.KEYMAP and config.BINS to change.

[HW] marks lines that are part of the keypad -> app chain.
"""
import os                                                   # list the sample images folder

import streamlit as st                                      # the web UI framework

import config                                               # all settings (incl. KEYMAP)
from services import ai_service, cv_processor, msp_analyzer  # coastal map "brains"
from services import classifier                              # smart bin: photo -> material
from services.serial_link import BinLink                     # [HW] smart bin: laptop -> ESP32 servo
from ui.keyboard import button_label, enable_shortcuts      # [HW] keypad bridge
from ui.map_view import build_map                           # draws the map
from ui import bin_sim                                      # virtual bin: animated servo dial

st.set_page_config(page_title="Coastal MSP Planner", page_icon="🌊", layout="wide")  # browser tab + wide layout


# ---------- data (cached so it loads once) ---------------------------------
@st.cache_data                                              # run once, then reuse the result on reruns
def load_data():
    features = msp_analyzer.load_features()                 # read every polygon from zones.geojson
    reports = msp_analyzer.analyze_all(features)            # compute coverage + conflicts for each zone
    return features, reports                                # map shapes + zone reports


features, reports = load_data()                             # get the data (from cache after the first run)

# ---------- state ------------------------------------------------------------
# Streamlit reruns this whole file on every click/key press; session_state remembers values between runs.
st.session_state.setdefault("zone_idx", 0)                  # which zone is selected (starts at the first)
st.session_state.setdefault("visible", set(config.LAYERS))  # which layers are on (start with all on)
st.session_state.setdefault("analyses", {})                 # saved AI results: zone_id -> AIAnalysis
st.session_state.setdefault("cv_result", None)              # last image-analysis result (if any)
st.session_state.setdefault("bin_counts", {b: 0 for b in config.BINS})  # items sorted per bin
st.session_state.setdefault("sort_log", [])                 # recent sorts, newest first
st.session_state.setdefault("last_photo", None)             # last camera frame (RGB) for display
st.session_state.setdefault("last_sort", None)              # last SortResult
st.session_state.setdefault("sim_angles", [])               # angles the virtual bin should animate
st.session_state.setdefault("sim_highlight", None)          # bin to highlight on the dial
st.session_state.setdefault("sim_seq", 0)                   # bumps on every move so the animation replays


@st.cache_resource                                          # open the serial port once, keep it open
def get_link() -> BinLink:
    return BinLink()                                        # [HW] finds the ESP32 or goes simulated


link = get_link()


# ---------- actions (shared by buttons and keypad) ---------------------------
def prev_zone():                                            # laptop ← key / Prev button
    st.session_state.zone_idx = (st.session_state.zone_idx - 1) % len(reports)  # go back one, wrap around


def next_zone():                                            # laptop → key / Next button
    st.session_state.zone_idx = (st.session_state.zone_idx + 1) % len(reports)  # go forward one, wrap around


def toggle_layer(kind: str):                                # map layer buttons
    st.session_state.visible ^= {kind}                      # [HW] add the layer if hidden, remove if shown


def run_analysis():                                         # map "AI insights" button
    report = reports[st.session_state.zone_idx]             # the currently selected zone
    try:
        st.session_state.analyses[report.zone_id] = ai_service.analyze(   # ask the AI about this zone...
            report, st.session_state.cv_result, provider=st.session_state.provider  # ...with image data if any
        )
    except Exception as e:                                  # every provider failed
        st.session_state.analyses[report.zone_id] = None    # mark this zone as "failed"
        st.session_state.last_error = str(e)                # keep the message to show the user


def record(bin_name: str, how: str, label: str = "", confidence: float = 0.0):
    """Tilt the slope into a bin and count it."""
    angle = config.BINS[bin_name]
    reply = link.tilt(angle)                                # [HW] servo moves the slope
    st.session_state.bin_counts[bin_name] += 1
    st.session_state.sort_log.insert(0, {"bin": bin_name, "angle": angle, "how": how,
                                         "label": label, "confidence": confidence, "board": reply})
    st.session_state.sort_log = st.session_state.sort_log[:20]
    st.session_state.sim_angles = [angle]                   # virtual bin replays this move
    st.session_state.sim_highlight = bin_name
    st.session_state.sim_seq += 1


def test_all_bins():                                        # [HW] swing to every bin in turn (no counting)
    angles = list(config.BINS.values())
    st.session_state.sim_angles = angles
    st.session_state.sim_highlight = None
    st.session_state.sim_seq += 1
    replies = [link.tilt(a) for a in angles]                # [HW] real servo moves if the ESP32 is connected
    st.session_state.test_replies = replies


def scan():                                                 # [HW] keypad key 1 or IR sensor ends up here
    try:
        frame = classifier.capture()                        # webcam photo (BGR)
    except Exception as e:
        st.session_state.last_sort, st.session_state.bin_error = None, str(e)
        return
    st.session_state.last_photo = frame[:, :, ::-1]         # BGR -> RGB for display
    st.session_state.bin_error = ""
    result = classifier.classify(frame, method=st.session_state.get("classifier_choice"))
    st.session_state.last_sort = result
    if result.bin:                                          # AI made a decision -> sort it
        record(result.bin, result.method, result.label, result.confidence)


def manual_sort(i: int):                                    # [HW] keypad keys 2, 3, 4 end up here
    record(list(config.BINS)[i], "manual")


# ---------- sidebar ------------------------------------------------------------
with st.sidebar:                                            # everything below goes in the left panel
    st.header("Settings")                                   # panel title
    st.selectbox(                                           # dropdown to choose the AI
        "AI provider", list(ai_service.PROVIDERS),          # options: claude, ollama, mock
        index=list(ai_service.PROVIDERS).index(config.AI_PROVIDER), key="provider",  # default from .env
        help="claude costs API credits; ollama is local and free; mock is for UI testing",
    )
    st.caption("If the chosen provider fails, the app falls back to: " + " → ".join(config.AI_FALLBACKS))
    st.divider()                                            # horizontal line
    st.subheader("Smart bin")
    st.selectbox("Classifier", ["teachable", "llava", "manual"],
                 index=["teachable", "llava", "manual"].index(config.CLASSIFIER), key="classifier_choice",
                 help="teachable = team's Teachable Machine model; llava = Ollama vision model; manual = keys 2-4")
    st.caption(("🟢 ESP32 connected: " + link.port) if not link.simulated
               else ("🟡 Simulated (no ESP32): " + link.error))     # [HW] connection status
    if link.simulated and st.button("Retry ESP32 connection"):      # [HW] plugged in after starting?
        get_link.clear()
        st.rerun()
    st.subheader("Keypad")                                  # [HW] reminder of what each key does
    names = list(config.BINS)
    st.markdown(f"`1` scan item (or IR sensor)  \n`2` {names[0]} · `3` {names[1]} · `4` {names[2]}  \n"
                "`←` `→` switch map zones (laptop)")
    if st.checkbox("Show renewable energy sites", value="energy" in st.session_state.visible):  # energy has no key
        st.session_state.visible.add("energy")              # ticked -> show energy layer
    else:
        st.session_state.visible.discard("energy")          # unticked -> hide it
    st.divider()
    st.caption("Map data in data/zones.geojson is SAMPLE data for the demo.")  # honesty label

# ---------- header -------------------------------------------------------------
enable_shortcuts()                                          # [HW] start listening for keypad / IR key presses
report = reports[st.session_state.zone_idx]                 # the zone to display on the map tab

st.title("♻️ Smart Coastal Bin")                            # page title
st.caption("Sorting waste before it reaches the sea, and mapping where coastal litter pressure is highest")

tab_bin, tab_map, tab_image = st.tabs(["Smart bin", "Planning map", "Coastline image analysis"])

# ---------- tab 0: smart bin ---------------------------------------------------
with tab_bin:
    names = list(config.BINS)
    c = st.columns(4)                                       # [HW] four buttons = four physical keys
    c[0].button(button_label("scan", "Scan item"), on_click=scan,
                use_container_width=True, type="primary")   # [HW] "[1] Scan item"
    for i in range(3):                                      # [HW] "[2] Plastic", "[3] Paper", "[4] Metal"
        c[i + 1].button(button_label(f"sort_{i}", names[i].capitalize()), on_click=manual_sort,
                        args=(i,), use_container_width=True)
    if len(names) > 3:                                      # extra bins (no key) get their own button
        for extra in names[3:]:
            st.button(f"Sort into {extra}", on_click=record, args=(extra, "manual"))

    st.button("▶ Test all bins (servo + virtual bin)", on_click=test_all_bins,
              help="Swings to every bin angle in turn. Moves the real servo if the ESP32 is connected; counts don't change.")

    if st.session_state.get("bin_error"):
        st.error(st.session_state.bin_error)

    left, right = st.columns([3, 2])
    with left:
        if st.session_state.last_photo is not None:
            st.image(st.session_state.last_photo, caption="Last scan", use_container_width=True)
        else:
            st.info("Place an item on the slope (the IR sensor scans automatically) or press **1**.")
    with right:
        r = st.session_state.last_sort
        if r is not None:
            if r.bin:
                st.markdown(f"### → **{r.bin.capitalize()}**  ({r.angle}°)")
                st.caption(f"Model said: {r.label} · confidence {r.confidence:.0%} · via {r.method}")
            else:
                st.warning("No AI decision. Sort manually with keys 2–4.")
            if r.note:
                st.caption(r.note)
        st.markdown("**Items sorted**")
        total = sum(st.session_state.bin_counts.values()) or 1
        for b, n in st.session_state.bin_counts.items():
            st.progress(n / total, text=f"{b.capitalize()}: {n}")
        if st.session_state.sort_log:
            st.markdown("**Recent**")
            for e in st.session_state.sort_log[:5]:
                how = f"{e['how']}" + (f" · {e['confidence']:.0%}" if e["how"] != "manual" else "")
                st.caption(f"{e['bin']} ({e['angle']}°) · {how} · board: {e['board']}")

    st.markdown("**Virtual bin**: the servo dial, showing exactly what the code tells the servo to do")
    bin_sim.render(st.session_state.sim_angles, st.session_state.sim_highlight,
                   live=not link.simulated, seq=st.session_state.sim_seq)
    if st.session_state.get("test_replies"):
        st.caption("Test all bins, board replies: " + " · ".join(st.session_state.test_replies))

# ---------- tab 1: map + zone report ------------------------------------------
with tab_map:
    # map controls (moved here from the top of the page)
    cols = st.columns(4)
    for col, kind in zip(cols[:3], ["conservation", "shipping", "waste"]):
        on = "✅" if kind in st.session_state.visible else "⬜"   # show whether the layer is on
        col.button(f"{on} {config.LAYERS[kind]['label']}", on_click=toggle_layer, args=(kind,),
                   use_container_width=True)
    cols[3].button("AI insights", on_click=run_analysis, use_container_width=True)
    n1, n2, n3 = st.columns([1, 3, 1])
    n1.button(button_label("prev_zone", "Prev zone"), on_click=prev_zone, use_container_width=True)  # "[←] Prev zone"
    n2.markdown(f"<div style='text-align:center;padding-top:6px'><b>{report.name}</b> "
                f"({st.session_state.zone_idx + 1}/{len(reports)})</div>", unsafe_allow_html=True)
    n3.button(button_label("next_zone", "Next zone"), on_click=next_zone, use_container_width=True)  # "[→] Next zone"

    left, right = st.columns([3, 2])                        # map on the left, report on the right
    with left:
        st.pydeck_chart(build_map(features, report.zone_id, st.session_state.visible))  # [HW] map reflects keys 1-3
        legend = ""                                         # build one coloured square + label per layer
        for layer in config.LAYERS.values():
            r, g, b, _ = layer["color"]                     # layer colour from config
            legend += (f"<span style='display:inline-block;width:12px;height:12px;"
                       f"background:rgb({r},{g},{b});margin:0 6px 0 14px'></span>{layer['label']}")
        st.markdown(legend, unsafe_allow_html=True)         # show the legend under the map
    with right:
        st.subheader(f"{report.name}")                      # zone name
        st.caption(report.description)                      # short description
        st.metric("Area", f"{report.area_km2} km²")         # zone size

        st.markdown("**Activity coverage**")
        for kind, share in report.coverage.items():         # one bar per layer
            r, g, b, _ = config.LAYERS[kind]["color"]       # same colour as on the map
            st.markdown(                                    # HTML bar (st.progress can't change colour)
                f"{config.LAYERS[kind]['label']}: {share:.0%}"
                f"<div style='background:#e6e6e6;border-radius:4px;margin-bottom:10px'>"
                f"<div style='width:{share * 100:.0f}%;height:8px;background:rgb({r},{g},{b});border-radius:4px'></div></div>",
                unsafe_allow_html=True,
            )

        st.markdown("**Conflicts**")
        if report.conflicts:                                # any overlapping activities?
            for c in report.conflicts:                      # list each one
                icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}[c.severity]  # colour by severity
                st.write(f"{icon} {config.LAYERS[c.a]['label']} vs {config.LAYERS[c.b]['label']} — "
                         f"{c.share:.0%} of zone ({c.severity})")  # readable names, e.g. "Protected zones vs ..."
        else:
            st.write("✅ No overlapping activities")

        st.divider()
        analysis = st.session_state.analyses.get(report.zone_id)  # saved AI result for this zone (if any)
        if analysis:                                        # we have a result -> show it
            risk_icon = {"high": "🔴", "medium": "🟠", "low": "🟢"}.get(analysis.risk_level, "⚪")
            st.markdown(f"**AI insights** {risk_icon} risk: **{analysis.risk_level}**")
            st.write(analysis.summary)                      # AI's short summary
            for r in analysis.recommendations:              # AI's suggested actions
                st.markdown(f"- {r}")
            st.caption(f"Answered by: {analysis.provider}") # which AI actually answered
        elif report.zone_id in st.session_state.analyses:   # we tried, but it failed
            st.error(f"AI analysis failed: {st.session_state.get('last_error', 'unknown error')}")
        else:                                               # not analysed yet
            st.info("Press **AI insights** to analyse this zone.")

# ---------- tab 2: image analysis --------------------------------------------
with tab_image:
    st.write("Upload an aerial/satellite image of a coastline, or use a sample.")
    method = st.radio("Water detection method", list(cv_processor.METHODS), horizontal=True)  # hsv or otsu

    samples = sorted(f for f in os.listdir(config.SAMPLES_DIR) if f.lower().endswith((".png", ".jpg", ".jpeg")))  # demo images
    col_up, col_sample = st.columns(2)                      # upload box | sample picker
    upload = col_up.file_uploader("Upload image", type=["png", "jpg", "jpeg"])
    sample = col_sample.selectbox("…or pick a sample", ["(none)"] + samples)

    img, name = None, None                                  # nothing chosen yet
    if upload:                                              # user uploaded a file
        img, name = cv_processor.load_image_bytes(upload.read()), "upload"
    elif sample != "(none)":                                # user picked a sample
        img, name = cv_processor.load_image(os.path.join(config.SAMPLES_DIR, sample)), sample.rsplit(".", 1)[0]

    if img is not None:                                     # we have an image -> analyse it
        result = cv_processor.process(img, method=method, name=name)  # measure water + shoreline
        st.session_state.cv_result = result                 # save it so key 4's AI analysis can use it
        a, b = st.columns(2)                                # original | overlay side by side
        a.image(img[:, :, ::-1], caption="Original", use_container_width=True)  # BGR -> RGB for display
        b.image(result.overlay_path, caption=f"Water mask ({method}) + shoreline", use_container_width=True)
        m1, m2 = st.columns(2)
        m1.metric("Water coverage", f"{result.water_ratio:.0%}")
        m2.metric("Shoreline length", f"{result.shoreline_px} px")
        st.caption("These numbers are included in the next AI analysis. "
                   "A change in water coverage is not by itself proof of erosion — "
                   "tide, season, clouds and resolution all affect it.")  # honest limitation
