"""Coastal MSP Planner — Streamlit app.  Run:  streamlit run app.py

Keypad:  1 = protected zones   2 = shipping lanes   3 = waste/runoff   4 = AI insights
Laptop:  ← / → switch zones.   Edit config.KEYMAP to change.

[HW] marks lines that are part of the keypad -> app chain.
"""
import os                                                   # list the sample images folder

import streamlit as st                                      # the web UI framework

import config                                               # all settings (incl. KEYMAP)
from services import ai_service, cv_processor, msp_analyzer  # our three "brains"
from ui.keyboard import button_label, enable_shortcuts      # [HW] keypad bridge
from ui.map_view import build_map                           # draws the map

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


# ---------- actions (shared by buttons and keypad) ---------------------------
def prev_zone():                                            # laptop ← key / Prev button
    st.session_state.zone_idx = (st.session_state.zone_idx - 1) % len(reports)  # go back one, wrap around


def next_zone():                                            # laptop → key / Next button
    st.session_state.zone_idx = (st.session_state.zone_idx + 1) % len(reports)  # go forward one, wrap around


def toggle_layer(kind: str):                                # [HW] keypad keys 1, 2, 3 end up here
    st.session_state.visible ^= {kind}                      # [HW] add the layer if hidden, remove if shown


def run_analysis():                                         # [HW] keypad key 4 ends up here
    report = reports[st.session_state.zone_idx]             # the currently selected zone
    try:
        st.session_state.analyses[report.zone_id] = ai_service.analyze(   # ask the AI about this zone...
            report, st.session_state.cv_result, provider=st.session_state.provider  # ...with image data if any
        )
    except Exception as e:                                  # every provider failed
        st.session_state.analyses[report.zone_id] = None    # mark this zone as "failed"
        st.session_state.last_error = str(e)                # keep the message to show the user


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
    st.subheader("Keypad")                                  # [HW] reminder of what each key does
    st.markdown("`1` protected zones · `2` shipping lanes  \n`3` waste/runoff · `4` AI insights  \n`←` `→` switch zones (laptop)")
    if st.checkbox("Show renewable energy sites", value="energy" in st.session_state.visible):  # energy has no key
        st.session_state.visible.add("energy")              # ticked -> show energy layer
    else:
        st.session_state.visible.discard("energy")          # unticked -> hide it
    st.divider()
    st.caption("Map data in data/zones.geojson is SAMPLE data for the demo.")  # honesty label

# ---------- header + controls ------------------------------------------------
enable_shortcuts()                                          # [HW] start listening for keypad key presses
report = reports[st.session_state.zone_idx]                 # the zone to display this run

st.title("🌊 Coastal MSP Planner")                          # page title
st.caption("Managing shared coastal resources: protecting habitats, cutting waste and runoff, "
           "and balancing shipping and energy use")         # one-line pitch

# Row 1: the four keypad keys
cols = st.columns(4)                                        # [HW] four buttons = four physical keys
for col, kind in zip(cols[:3], ["conservation", "shipping", "waste"]):  # [HW] keys 1, 2, 3
    on = "✅" if kind in st.session_state.visible else "⬜"   # show whether the layer is on
    col.button(button_label(f"toggle_{kind}", f"{on} {config.LAYERS[kind]['label']}"),  # [HW] label "[1] ✅ Protected zones"
               on_click=toggle_layer, args=(kind,), use_container_width=True)  # [HW] key press/click -> toggle_layer
cols[3].button(button_label("analyze", "AI insights"), on_click=run_analysis,  # [HW] key 4 -> "[4] AI insights"
               use_container_width=True, type="primary")    # highlighted button

# Row 2: zone navigation (laptop arrow keys)
n1, n2, n3 = st.columns([1, 3, 1])                          # small | wide | small
n1.button(button_label("prev_zone", "Prev zone"), on_click=prev_zone, use_container_width=True)  # "[←] Prev zone"
n2.markdown(f"<div style='text-align:center;padding-top:6px'><b>{report.name}</b> "
            f"({st.session_state.zone_idx + 1}/{len(reports)})</div>", unsafe_allow_html=True)  # e.g. "Zone 2 (2/4)"
n3.button(button_label("next_zone", "Next zone"), on_click=next_zone, use_container_width=True)  # "[→] Next zone"

tab_map, tab_image = st.tabs(["Planning map", "Coastline image analysis"])  # two tabs

# ---------- tab 1: map + zone report ------------------------------------------
with tab_map:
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
            st.info("Press **4** (or the AI insights button) to analyse this zone.")  # [HW] prompt to press key 4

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
