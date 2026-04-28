"""
piracy_zones.py
---------------
Provides static piracy / maritime risk zone data (no API key required).
Data sourced from publicly available IMB Piracy Reporting Centre regions
and general maritime risk advisories.

Usage:
    from piracy_zones import get_risk_zones, check_route_through_zones
    zones = get_risk_zones()
    hits = check_route_through_zones(route_lats, route_lons)
"""

from dataclasses import dataclass
from typing import List, Tuple, Optional
import math


@dataclass
class RiskZone:
    name: str
    severity: str          # 'critical', 'high', 'moderate'
    description: str
    # Bounding box: (min_lat, max_lat, min_lon, max_lon)
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float
    color: str             # Plotly-compatible color string
    fill_opacity: float


def get_risk_zones() -> List[RiskZone]:
    """
    Return list of known maritime risk zones.
    Sources: IMB PRC Annual Reports, UKMTO advisories, EU NAVFOR.
    All coordinates are approximate bounding boxes.
    """
    return [
        # ── HIGH RISK / CRITICAL ──────────────────────────────────────────
        RiskZone(
            name="Gulf of Aden",
            severity="critical",
            description="High piracy risk — Somali pirates. UKMTO registered transit recommended.",
            min_lat=10.0, max_lat=16.0, min_lon=42.0, max_lon=55.0,
            color="rgba(220,50,50,0.25)", fill_opacity=0.25,
        ),
        RiskZone(
            name="Somali Basin",
            severity="critical",
            description="Extended piracy zone — armed robbery and hijacking incidents reported.",
            min_lat=0.0, max_lat=12.0, min_lon=48.0, max_lon=65.0,
            color="rgba(220,50,50,0.20)", fill_opacity=0.20,
        ),
        RiskZone(
            name="Gulf of Guinea",
            severity="critical",
            description="Highest global piracy rate — crew kidnappings, armed robbery off Nigeria/Benin/Togo.",
            min_lat=-2.0, max_lat=8.0, min_lon=0.0, max_lon=10.0,
            color="rgba(220,50,50,0.25)", fill_opacity=0.25,
        ),
        RiskZone(
            name="Strait of Malacca (southern)",
            severity="high",
            description="Petty theft and armed robbery. Exercise heightened vigilance.",
            min_lat=1.0, max_lat=6.0, min_lon=100.0, max_lon=104.5,
            color="rgba(230,120,20,0.20)", fill_opacity=0.20,
        ),
        RiskZone(
            name="Sulu & Celebes Sea",
            severity="high",
            description="Kidnap-for-ransom incidents by Abu Sayyaf group.",
            min_lat=4.0, max_lat=12.0, min_lon=117.0, max_lon=125.0,
            color="rgba(230,120,20,0.22)", fill_opacity=0.22,
        ),

        # ── MODERATE ─────────────────────────────────────────────────────
        RiskZone(
            name="Red Sea (northern)",
            severity="high",
            description="Houthi missile and drone threat to commercial vessels since late 2023.",
            min_lat=12.0, max_lat=22.0, min_lon=38.0, max_lon=44.0,
            color="rgba(230,120,20,0.22)", fill_opacity=0.22,
        ),
        RiskZone(
            name="Strait of Hormuz",
            severity="moderate",
            description="Geopolitical tension — vessel seizures reported. Naval escorts available.",
            min_lat=24.0, max_lat=27.5, min_lon=54.0, max_lon=60.0,
            color="rgba(230,180,20,0.18)", fill_opacity=0.18,
        ),
        RiskZone(
            name="Singapore Strait",
            severity="moderate",
            description="Petty theft while anchored. Low violence, high frequency.",
            min_lat=1.1, max_lat=1.5, min_lon=103.5, max_lon=104.5,
            color="rgba(230,180,20,0.15)", fill_opacity=0.15,
        ),
        RiskZone(
            name="West Africa (Ivory Coast–Ghana)",
            severity="moderate",
            description="Opportunistic armed robbery at anchorage.",
            min_lat=3.0, max_lat=7.0, min_lon=-5.0, max_lon=2.0,
            color="rgba(230,180,20,0.18)", fill_opacity=0.18,
        ),
        RiskZone(
            name="Peru / Ecuador coast",
            severity="moderate",
            description="Petty theft at anchorage in Callao and Guayaquil approaches.",
            min_lat=-15.0, max_lat=2.0, min_lon=-82.0, max_lon=-76.0,
            color="rgba(230,180,20,0.15)", fill_opacity=0.15,
        ),
    ]


def zone_severity_order(severity: str) -> int:
    return {"critical": 0, "high": 1, "moderate": 2}.get(severity, 3)


def point_in_zone(lat: float, lon: float, zone: RiskZone) -> bool:
    """Check if a lat/lon point falls inside a zone's bounding box."""
    return (zone.min_lat <= lat <= zone.max_lat and
            zone.min_lon <= lon <= zone.max_lon)


def check_route_through_zones(
    route_lats: List[float],
    route_lons: List[float],
    zones: Optional[List[RiskZone]] = None,
) -> List[RiskZone]:
    """
    Check which risk zones a route passes through.

    Args:
        route_lats: List of latitude points along the route.
        route_lons: List of longitude points along the route.
        zones:      Optional list of RiskZone objects (defaults to get_risk_zones()).

    Returns:
        List of RiskZone objects the route intersects, sorted by severity.
    """
    if zones is None:
        zones = get_risk_zones()

    hit_zones = set()
    for lat, lon in zip(route_lats, route_lons):
        for zone in zones:
            if point_in_zone(lat, lon, zone):
                hit_zones.add(zone.name)

    matched = [z for z in zones if z.name in hit_zones]
    matched.sort(key=lambda z: zone_severity_order(z.severity))
    return matched


def build_zone_map_traces(zones: Optional[List[RiskZone]] = None) -> List[dict]:
    """
    Build Plotly Scattermapbox traces for all risk zones (filled bounding boxes).

    Returns:
        List of dicts, each a go.Scattermapbox-compatible trace dict.
        Pass directly to fig.add_trace(go.Scattermapbox(**trace)).
    """
    if zones is None:
        zones = get_risk_zones()

    traces = []
    for zone in zones:
        # Draw bounding box as a closed polygon
        lats = [
            zone.min_lat, zone.min_lat,
            zone.max_lat, zone.max_lat,
            zone.min_lat,
        ]
        lons = [
            zone.min_lon, zone.max_lon,
            zone.max_lon, zone.min_lon,
            zone.min_lon,
        ]
        severity_label = zone.severity.upper()
        traces.append(dict(
            lat=lats,
            lon=lons,
            mode="lines",
            fill="toself",
            fillcolor=zone.color,
            line=dict(width=1, color=zone.color.replace("0.2", "0.6").replace("0.15", "0.5").replace("0.25", "0.7").replace("0.22", "0.6").replace("0.18", "0.55")),
            name=f"[{severity_label}] {zone.name}",
            hovertemplate=(
                f"<b>{zone.name}</b><br>"
                f"Severity: {zone.severity}<br>"
                f"{zone.description}<extra></extra>"
            ),
            showlegend=True,
        ))
    return traces


SEVERITY_COLORS = {
    "critical": "#DC3232",
    "high":     "#E67814",
    "moderate": "#E6B414",
}
