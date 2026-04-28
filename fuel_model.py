"""
fuel_model.py
-------------
Estimates fuel consumption and CO2 emissions for a voyage leg.

Fuel burn follows the Admiralty formula:
    fuel_rate (t/day) = displacement * (speed / speed_ref)^3 / fuel_coefficient

We simplify this to a per-vessel-type base rate scaled by speed and weather.

Usage:
    from fuel_model import FuelModel, VesselType
    model = FuelModel(vessel_type=VesselType.CONTAINER)
    result = model.calculate(speed_knots=15.0, weather_score=40.0, distance_nm=3200.0)
    print(result)
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict


class VesselType(str, Enum):
    CONTAINER   = "Container Ship"
    TANKER      = "Tanker"
    BULK        = "Bulk Carrier"
    GENERAL     = "General Cargo"
    FEEDER      = "Feeder Vessel"


# Base fuel consumption in metric tonnes per day at reference speed (knots)
# Source: industry averages (MAN Energy Solutions, Clarksons)
_VESSEL_PROFILES: Dict[VesselType, Dict] = {
    VesselType.CONTAINER: {"base_rate_tpd": 120.0, "ref_speed": 20.0, "displacement": 50000},
    VesselType.TANKER:    {"base_rate_tpd": 85.0,  "ref_speed": 15.0, "displacement": 80000},
    VesselType.BULK:      {"base_rate_tpd": 60.0,  "ref_speed": 14.0, "displacement": 70000},
    VesselType.GENERAL:   {"base_rate_tpd": 35.0,  "ref_speed": 14.0, "displacement": 15000},
    VesselType.FEEDER:    {"base_rate_tpd": 20.0,  "ref_speed": 13.0, "displacement": 8000},
}

# CO2 emission factor for Heavy Fuel Oil (HFO): 3.114 t CO2 per t fuel
# Source: IMO MEPC.1/Circ.684
CO2_FACTOR_HFO = 3.114

# Bunker price USD per metric tonne (approximate 2024 global average VLSFO)
DEFAULT_BUNKER_PRICE_USD = 600.0


@dataclass
class FuelResult:
    fuel_rate_tpd: float        # Fuel burn rate in metric tonnes per day
    total_fuel_tonnes: float    # Total fuel for the voyage leg
    co2_tonnes: float           # Total CO2 emissions
    voyage_days: float          # Duration in days
    fuel_cost_usd: float        # Estimated cost in USD
    weather_penalty_pct: float  # % extra fuel due to weather


class FuelModel:
    """
    Calculates fuel consumption and emissions for a given vessel type,
    speed, weather, and distance.
    """

    def __init__(
        self,
        vessel_type: VesselType = VesselType.CONTAINER,
        bunker_price_usd: float = DEFAULT_BUNKER_PRICE_USD,
    ):
        self.vessel_type = vessel_type
        self.bunker_price_usd = bunker_price_usd
        self._profile = _VESSEL_PROFILES[vessel_type]

    def calculate(
        self,
        speed_knots: float,
        weather_score: float,
        distance_nm: float,
    ) -> FuelResult:
        """
        Estimate fuel consumption for a voyage leg.

        Args:
            speed_knots:   Vessel speed in knots.
            weather_score: Weather severity score 0-100 (from data_processing.py).
            distance_nm:   Distance to travel in nautical miles.

        Returns:
            FuelResult dataclass with all calculated values.
        """
        if speed_knots <= 0:
            raise ValueError("Speed must be positive.")
        if distance_nm < 0:
            raise ValueError("Distance cannot be negative.")

        ref_speed    = self._profile["ref_speed"]
        base_rate    = self._profile["base_rate_tpd"]

        # Admiralty cube law: consumption scales with (speed / ref_speed)^3
        speed_factor = (speed_knots / ref_speed) ** 3
        base_fuel_rate_tpd = base_rate * speed_factor

        # Weather penalty: 0-25% extra consumption based on sea state
        # Heavy weather increases resistance significantly
        weather_penalty_pct = (weather_score / 100.0) * 25.0
        weather_multiplier  = 1.0 + (weather_penalty_pct / 100.0)

        fuel_rate_tpd = base_fuel_rate_tpd * weather_multiplier

        # Voyage duration in days (speed in knots = nm/hr, 24 hrs/day)
        voyage_hours = distance_nm / speed_knots
        voyage_days  = voyage_hours / 24.0

        total_fuel_tonnes = fuel_rate_tpd * voyage_days
        co2_tonnes        = total_fuel_tonnes * CO2_FACTOR_HFO
        fuel_cost_usd     = total_fuel_tonnes * self.bunker_price_usd

        return FuelResult(
            fuel_rate_tpd       = round(fuel_rate_tpd, 2),
            total_fuel_tonnes   = round(total_fuel_tonnes, 2),
            co2_tonnes          = round(co2_tonnes, 2),
            voyage_days         = round(voyage_days, 2),
            fuel_cost_usd       = round(fuel_cost_usd, 2),
            weather_penalty_pct = round(weather_penalty_pct, 1),
        )

    def slow_steam_saving(
        self,
        current_speed: float,
        reduced_speed: float,
        weather_score: float,
        distance_nm: float,
    ) -> Dict[str, float]:
        """
        Calculate fuel and cost savings from reducing speed (slow steaming).

        Args:
            current_speed:  Current vessel speed in knots.
            reduced_speed:  Proposed slow-steam speed in knots.
            weather_score:  Current weather severity score.
            distance_nm:    Remaining distance in nautical miles.

        Returns:
            Dict with fuel_saved_tonnes, co2_saved_tonnes, cost_saved_usd,
            extra_hours (additional voyage time).
        """
        if reduced_speed >= current_speed:
            raise ValueError("Reduced speed must be less than current speed.")

        current = self.calculate(current_speed, weather_score, distance_nm)
        reduced = self.calculate(reduced_speed, weather_score, distance_nm)

        extra_hours = (distance_nm / reduced_speed) - (distance_nm / current_speed)

        return {
            "fuel_saved_tonnes": round(current.total_fuel_tonnes - reduced.total_fuel_tonnes, 2),
            "co2_saved_tonnes":  round(current.co2_tonnes - reduced.co2_tonnes, 2),
            "cost_saved_usd":    round(current.fuel_cost_usd - reduced.fuel_cost_usd, 2),
            "extra_hours":       round(extra_hours, 1),
        }
