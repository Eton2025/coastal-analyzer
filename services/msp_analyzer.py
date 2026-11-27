"""Marine spatial planning logic: which activities overlap inside each zone.
(No hardware code here.)

Approach (simple and dependency-free): sprinkle a grid of points over a zone,
check which activity polygons each point falls in, and count. Good enough for
a hackathon demo; swap in shapely/geopandas later if you need exact areas.
"""
import json                                    # read the GeoJSON map file
import math                                    # cos() and radians() for area maths

import config                                  # file path, layers, conflict rules
from schemas import Conflict, ZoneReport       # the shapes we return

GRID_STEPS = 40                                # 40 x 40 = up to 1600 sample points per zone


# ---------- loading ----------------------------------------------------------
def load_features(path: str = config.ZONES_FILE) -> list[dict]:
    with open(path, encoding="utf-8") as f:    # open zones.geojson
        return json.load(f)["features"]        # return the list of polygons


def get_zones(features: list[dict]) -> list[dict]:
    return [f for f in features if f["properties"]["kind"] == "zone"]   # only planning zones


def get_layer(features: list[dict], kind: str) -> list[dict]:
    return [f for f in features if f["properties"]["kind"] == kind]     # only one activity type


# ---------- geometry helpers -------------------------------------------------
def _ring(feature: dict) -> list[list[float]]:
    """Outer ring of a Polygon feature as [[lon, lat], ...]."""
    return feature["geometry"]["coordinates"][0]   # GeoJSON stores the outline first


def point_in_polygon(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Ray-casting test: draw a line to the right of the point and count edge crossings.
    Odd number of crossings = inside, even = outside."""
    inside = False                             # start outside
    j = len(ring) - 1                          # previous corner (wraps to the last one)
    for i in range(len(ring)):                 # each edge from corner j to corner i
        xi, yi = ring[i]                       # this corner
        xj, yj = ring[j]                       # previous corner
        if (yi > lat) != (yj > lat):           # does the edge cross the point's latitude?
            x_cross = (xj - xi) * (lat - yi) / (yj - yi) + xi   # longitude where it crosses
            if lon < x_cross:                  # crossing is to the right of the point?
                inside = not inside            # flip inside/outside
        j = i                                  # move to the next edge
    return inside


def area_km2(ring: list[list[float]]) -> float:
    """Approximate polygon area (shoelace formula on a local flat projection)."""
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))   # average latitude
    km_per_deg_lat = 111.32                    # 1° latitude ≈ 111 km everywhere
    km_per_deg_lon = 111.32 * math.cos(lat0)   # 1° longitude shrinks away from the equator
    pts = [(p[0] * km_per_deg_lon, p[1] * km_per_deg_lat) for p in ring]  # degrees -> km
    s = 0.0                                    # running total
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):   # each edge (wrapping around)
        s += x1 * y2 - x2 * y1                 # shoelace step
    return abs(s) / 2                          # final area in km²


def _sample_points(ring: list[list[float]]) -> list[tuple[float, float]]:
    lons = [p[0] for p in ring]                # all longitudes of the zone's corners
    lats = [p[1] for p in ring]                # all latitudes
    pts = []                                   # points inside the zone
    for i in range(GRID_STEPS):                # grid columns
        for j in range(GRID_STEPS):            # grid rows
            lon = min(lons) + (max(lons) - min(lons)) * (i + 0.5) / GRID_STEPS  # centre of grid cell
            lat = min(lats) + (max(lats) - min(lats)) * (j + 0.5) / GRID_STEPS
            if point_in_polygon(lon, lat, ring):   # keep only points inside the zone
                pts.append((lon, lat))
    return pts


# ---------- main analysis ----------------------------------------------------
def analyze_zone(zone: dict, features: list[dict]) -> ZoneReport:
    ring = _ring(zone)                         # zone outline
    points = _sample_points(ring)              # grid points inside the zone
    n = max(len(points), 1)                    # how many (never 0, avoids dividing by zero)

    # For every sample point, which layers cover it?
    hits = {kind: [False] * len(points) for kind in config.LAYERS}   # layer -> [True/False per point]
    for kind in config.LAYERS:                 # for each activity layer...
        rings = [_ring(f) for f in get_layer(features, kind)]        # ...all its polygons
        for idx, (lon, lat) in enumerate(points):                    # for each point...
            hits[kind][idx] = any(point_in_polygon(lon, lat, r) for r in rings)  # ...inside any of them?

    coverage = {kind: round(sum(h) / n, 3) for kind, h in hits.items()}   # % of points covered per layer

    conflicts = []                             # clashes found in this zone
    for (a, b), severity in config.CONFLICT_RULES.items():           # each pair we care about
        both = sum(1 for x, y in zip(hits[a], hits[b]) if x and y)   # points covered by BOTH
        if both:                               # any overlap at all?
            conflicts.append(Conflict(a=a, b=b, severity=severity, share=round(both / n, 3)))
    conflicts.sort(key=lambda c: ({"high": 0, "medium": 1, "low": 2}[c.severity], -c.share))  # worst, biggest first

    props = zone["properties"]                 # zone's name, id, description
    return ZoneReport(                         # package everything up
        zone_id=props["id"],
        name=props["name"],
        description=props.get("description", ""),
        area_km2=round(area_km2(ring), 1),
        coverage=coverage,
        conflicts=conflicts,
    )


def analyze_all(features: list[dict]) -> list[ZoneReport]:
    return [analyze_zone(z, features) for z in get_zones(features)]   # one report per zone
