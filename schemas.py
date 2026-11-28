"""Data shapes passed between services and the UI. (No hardware code here.)
Pydantic checks that every field has the right type, so bad data fails early.
"""
from typing import Optional           # "Optional[str]" = a str or None (works on Python 3.9)

from pydantic import BaseModel        # base class that adds type checking


class Conflict(BaseModel):            # one clash between two activities in a zone
    a: str                            # first activity, e.g. "conservation"
    b: str                            # second activity, e.g. "shipping"
    severity: str                     # low | medium | high (from config.CONFLICT_RULES)
    share: float                      # fraction of the zone where both overlap (0-1)


class ZoneReport(BaseModel):
    """Output of msp_analyzer for one planning zone."""
    zone_id: str                      # short id, e.g. "Z1"
    name: str                         # display name
    description: str                  # one-line context
    area_km2: float                   # zone size in km²
    coverage: dict[str, float]        # layer -> fraction of zone covered (0-1)
    conflicts: list[Conflict]         # every clash found, worst first


class CVResult(BaseModel):
    """Output of cv_processor for one image."""
    width: int                        # image width after resizing (px)
    height: int                       # image height after resizing (px)
    water_ratio: float                # fraction of pixels classed as water
    shoreline_px: int                 # length of the land/water boundary in pixels
    method: str                       # which segmentation method produced the mask
    overlay_path: Optional[str] = None   # file path of the overlay picture


class AIAnalysis(BaseModel):
    """What the LLM must return (as JSON)."""
    summary: str                      # short explanation
    risk_level: str                   # low | medium | high
    key_conflicts: list[str]          # the clashes the AI thinks matter most
    recommendations: list[str]        # suggested actions
    provider: str = ""                # filled in by ai_service: who answered


class SortResult(BaseModel):
    """Output of classifier for one item on the smart bin."""
    label: str                        # what the model said, e.g. "0 Plastic"
    confidence: float                 # 0-1 (llava gives a fixed value)
    method: str                       # teachable | llava | manual
    bin: str                          # chosen bin, e.g. "plastic" ("" = no decision)
    angle: int                        # servo angle for that bin
    note: str = ""                    # fallback messages, if any
