"""Builds the pydeck map: planning zones + activity layers.
No hardware code here, but which layers appear is decided by keypad keys 1-3
(passed in as `visible`).
"""
import copy                                    # make safe copies so we don't change the original data

import pydeck as pdk                           # map library that Streamlit can display

import config                                  # layer colours and map centre


def _colored(features: list[dict], color: list[int]) -> dict:
    feats = copy.deepcopy(features)            # copy, so the cached data stays untouched
    for f in feats:                            # for every polygon...
        f["properties"]["fill"] = color        # ...store the colour it should be drawn in
    return {"type": "FeatureCollection", "features": feats}  # standard GeoJSON wrapper


def build_map(features: list[dict], selected_zone_id: str, visible: set[str]) -> pdk.Deck:
    layers = []                                # map layers, drawn bottom to top

    # Activity layers that are switched on
    for kind, style in config.LAYERS.items():  # conservation, shipping, waste, energy
        if kind not in visible:                # turned off (by keypad key 1/2/3 or the sidebar)?
            continue                           # skip it
        layer_feats = [f for f in features if f["properties"]["kind"] == kind]  # polygons of this type
        layers.append(pdk.Layer(
            "GeoJsonLayer",                    # draw GeoJSON polygons
            _colored(layer_feats, style["color"]),  # with this layer's colour
            id=f"layer-{kind}",                # unique name
            filled=True,                       # fill the shape
            stroked=False,                     # no outline
            get_fill_color="properties.fill",  # read colour from each feature
            pickable=True,                     # enable hover tooltips
        ))

    # Planning zones: outlines, selected one highlighted
    zones = [f for f in features if f["properties"]["kind"] == "zone"]          # all planning zones
    others = [z for z in zones if z["properties"]["id"] != selected_zone_id]    # not selected
    chosen = [z for z in zones if z["properties"]["id"] == selected_zone_id]    # the selected one
    layers.append(pdk.Layer(
        "GeoJsonLayer", _colored(others, [0, 0, 0, 0]), id="zones",            # transparent fill
        filled=True, stroked=True, get_fill_color="properties.fill",
        get_line_color=[120, 120, 120], line_width_min_pixels=1, pickable=True,  # thin grey outline
    ))
    layers.append(pdk.Layer(
        "GeoJsonLayer", _colored(chosen, [255, 255, 255, 40]), id="zone-selected",  # faint white fill
        filled=True, stroked=True, get_fill_color="properties.fill",
        get_line_color=[255, 215, 0], line_width_min_pixels=4, pickable=True,  # thick gold outline
    ))

    view = pdk.ViewState(                      # where the camera starts
        latitude=config.MAP_CENTER["lat"],
        longitude=config.MAP_CENTER["lon"],
        zoom=config.MAP_CENTER["zoom"],
    )
    return pdk.Deck(                           # the finished map
        layers=layers,
        initial_view_state=view,
        tooltip={"text": "{name}\n{description}"},  # text shown when hovering a shape
        map_style=None,                        # default basemap; no API key needed
    )
