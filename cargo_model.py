"""
cargo_model.py
--------------
Models the effect of cargo weight and type on vessel speed, fuel efficiency,
and schedule adherence.

Usage:
    from cargo_model import CargoModel, CargoType
    model = CargoModel()
    impact = model.calculate_impact(
        cargo_type=CargoType.HEAVY,
        cargo_tonnes=45000,
        vessel_capacity_tonnes=60000,
        base_speed_knots=18.0,
    )
    print(impact.effective_speed_knots)
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional
from datetime import datetime


class CargoType(str, Enum):
    LIGHT      = "Light (electronics, textiles)"
    GENERAL    = "General (mixed goods)"
    HEAVY      = "Heavy (machinery, steel)"
    BULK_DRY   = "Bulk dry (grain, coal)"
    LIQUID     = "Liquid (chemicals, oils)"
    REEFER     = "Refrigerated (perishables)"
    HAZMAT     = "Hazardous materials"


# Speed penalty coefficient per cargo type (fraction of max speed lost at full load)
_TYPE_SPEED_PENALTY: Dict[CargoType, float] = {
    CargoType.LIGHT:    0.05,
    CargoType.GENERAL:  0.08,
    CargoType.HEAVY:    0.14,
    CargoType.BULK_DRY: 0.12,
    CargoType.LIQUID:   0.10,
    CargoType.REEFER:   0.07,
    CargoType.HAZMAT:   0.09,
}

# Extra fuel penalty per cargo type at full load (%)
_TYPE_FUEL_PENALTY: Dict[CargoType, float] = {
    CargoType.LIGHT:    3.0,
    CargoType.GENERAL:  6.0,
    CargoType.HEAVY:    15.0,
    CargoType.BULK_DRY: 12.0,
    CargoType.LIQUID:   10.0,
    CargoType.REEFER:   8.0,   # Reefer also draws power for refrigeration
    CargoType.HAZMAT:   5.0,
}

# Handling time at port per cargo type (hours) — affects port stop duration
_PORT_HANDLING_HOURS: Dict[CargoType, float] = {
    CargoType.LIGHT:    8.0,
    CargoType.GENERAL:  12.0,
    CargoType.HEAVY:    24.0,
    CargoType.BULK_DRY: 18.0,
    CargoType.LIQUID:   10.0,
    CargoType.REEFER:   6.0,
    CargoType.HAZMAT:   20.0,
}


@dataclass
class CargoImpact:
    cargo_type:             str
    cargo_tonnes:           float
    load_factor_pct:        float   # % of vessel capacity used
    effective_speed_knots:  float   # Speed after cargo penalty
    speed_reduction_knots:  float   # How much speed is lost
    fuel_penalty_pct:       float   # Extra fuel burn %
    port_handling_hours:    float   # Extra port handling time
    is_overloaded:          bool    # True if cargo exceeds vessel capacity


@dataclass
class ScheduleEntry:
    port:           str
    arrival_eta:    str     # ISO format datetime string
    departure_eta:  str
    reason:         str
    duration_hours: float


class CargoModel:
    """
    Calculates the effect of cargo on vessel performance and generates
    a voyage schedule with port ETAs.
    """

    def calculate_impact(
        self,
        cargo_type: CargoType,
        cargo_tonnes: float,
        vessel_capacity_tonnes: float,
        base_speed_knots: float,
    ) -> CargoImpact:
        """
        Calculate speed and fuel impact from cargo.

        Args:
            cargo_type:              Type of cargo being carried.
            cargo_tonnes:            Mass of cargo in metric tonnes.
            vessel_capacity_tonnes:  Maximum dead weight tonnage of vessel.
            base_speed_knots:        Design speed of vessel when empty/light.

        Returns:
            CargoImpact dataclass.
        """
        if cargo_tonnes < 0:
            raise ValueError("Cargo tonnes cannot be negative.")
        if vessel_capacity_tonnes <= 0:
            raise ValueError("Vessel capacity must be positive.")
        if base_speed_knots <= 0:
            raise ValueError("Speed must be positive.")

        is_overloaded   = cargo_tonnes > vessel_capacity_tonnes
        effective_cargo = min(cargo_tonnes, vessel_capacity_tonnes)
        load_factor     = effective_cargo / vessel_capacity_tonnes  # 0.0 – 1.0

        max_speed_penalty = _TYPE_SPEED_PENALTY[cargo_type]
        speed_reduction   = base_speed_knots * max_speed_penalty * load_factor
        effective_speed   = max(base_speed_knots - speed_reduction, 5.0)

        fuel_penalty_pct    = _TYPE_FUEL_PENALTY[cargo_type] * load_factor
        port_handling_hours = _PORT_HANDLING_HOURS[cargo_type]

        return CargoImpact(
            cargo_type            = cargo_type.value,
            cargo_tonnes          = round(cargo_tonnes, 1),
            load_factor_pct       = round(load_factor * 100, 1),
            effective_speed_knots = round(effective_speed, 2),
            speed_reduction_knots = round(speed_reduction, 2),
            fuel_penalty_pct      = round(fuel_penalty_pct, 1),
            port_handling_hours   = port_handling_hours,
            is_overloaded         = is_overloaded,
        )

    def build_schedule(
        self,
        departure_time: datetime,
        start_port: str,
        dest_port: str,
        distance_nm: float,
        effective_speed_knots: float,
        port_stops: List[Dict],
    ) -> List[ScheduleEntry]:
        """
        Build a full voyage schedule with ETA at each stop.

        Args:
            departure_time:         Voyage start datetime (UTC).
            start_port:             Name of departure port.
            dest_port:              Name of destination port.
            distance_nm:            Total voyage distance in nautical miles.
            effective_speed_knots:  Speed after cargo/weather adjustments.
            port_stops:             List of dicts: {port, distance_from_prev_nm,
                                    duration_hours, reason}

        Returns:
            List of ScheduleEntry objects in chronological order.
        """
        schedule: List[ScheduleEntry] = []
        current_time = departure_time
        remaining_nm = distance_nm

        for stop in port_stops:
            leg_nm     = stop.get("distance_from_prev_nm", 0.0)
            duration_h = stop.get("duration_hours", 12.0)
            reason     = stop.get("reason", "Port stop")
            port_name  = stop.get("port", "Unknown port")

            if effective_speed_knots > 0:
                transit_hours = leg_nm / effective_speed_knots
            else:
                transit_hours = 0.0

            from datetime import timedelta
            arrival   = current_time + timedelta(hours=transit_hours)
            departure = arrival + timedelta(hours=duration_h)

            schedule.append(ScheduleEntry(
                port           = port_name,
                arrival_eta    = arrival.isoformat(),
                departure_eta  = departure.isoformat(),
                reason         = reason,
                duration_hours = duration_h,
            ))

            current_time  = departure
            remaining_nm -= leg_nm

        # Final destination
        if effective_speed_knots > 0 and remaining_nm > 0:
            from datetime import timedelta
            final_transit = remaining_nm / effective_speed_knots
            final_arrival = current_time + timedelta(hours=final_transit)
        else:
            final_arrival = current_time

        schedule.append(ScheduleEntry(
            port           = dest_port,
            arrival_eta    = final_arrival.isoformat(),
            departure_eta  = final_arrival.isoformat(),
            reason         = "Final destination",
            duration_hours = 0.0,
        ))

        return schedule

    def schedule_adherence_score(
        self,
        planned_arrival: datetime,
        actual_arrival: datetime,
    ) -> Dict:
        """
        Score how well the vessel adhered to its original schedule.

        Returns:
            Dict with delay_hours, status ('On time', 'Minor delay',
            'Major delay'), and adherence_pct (100 = perfect).
        """
        from datetime import timedelta
        delta_hours = (actual_arrival - planned_arrival).total_seconds() / 3600

        if delta_hours <= 1.0:
            status = "On time"
            adherence_pct = 100.0
        elif delta_hours <= 6.0:
            status = "Minor delay"
            adherence_pct = max(0, 100 - delta_hours * 5)
        else:
            status = "Major delay"
            adherence_pct = max(0, 100 - delta_hours * 3)

        return {
            "delay_hours":    round(delta_hours, 1),
            "status":         status,
            "adherence_pct":  round(adherence_pct, 1),
        }
