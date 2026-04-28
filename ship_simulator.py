import math
from typing import Tuple, Optional


def _bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Compute initial bearing from (lat1, lon1) to (lat2, lon2) in degrees.
    0 = North, 90 = East, 180 = South, 270 = West.
    """
    rlat1 = math.radians(lat1)
    rlat2 = math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    x = math.sin(dlon) * math.cos(rlat2)
    y = math.cos(rlat1) * math.sin(rlat2) - math.sin(rlat1) * math.cos(rlat2) * math.cos(dlon)
    bearing_rad = math.atan2(x, y)
    return (math.degrees(bearing_rad) + 360) % 360


def _haversine_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance between two points in nautical miles."""
    R_nm = 3440.065  # Earth radius in nautical miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return R_nm * c


class ShipSimulator:
    """
    Simulates ship movement. Stores current position and moves toward a fixed
    destination; movement depends on speed. update_position() returns new lat/lon.
    Supports intermediate waypoints.
    """

    def __init__(
        self,
        latitude: float,
        longitude: float,
        speed: float,
        dest_latitude: Optional[float] = None,
        dest_longitude: Optional[float] = None,
    ):
        """
        Initialize the ship simulator.

        Args:
            latitude: Initial latitude (-90 to 90).
            longitude: Initial longitude (-180 to 180).
            speed: Ship speed in knots (nautical miles per hour).
            dest_latitude: Destination latitude. If None, ship does not move.
            dest_longitude: Destination longitude. If None, ship does not move.
        """
        if not (-90 <= latitude <= 90):
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        if not (-180 <= longitude <= 180):
            raise ValueError("Longitude must be between -180 and 180 degrees.")
        if speed < 0:
            raise ValueError("Speed must be non-negative.")

        self.latitude = latitude
        self.longitude = longitude
        self.speed = speed
        self._dest_lat = dest_latitude
        self._dest_lon = dest_longitude
        self.waypoints = [] # List of tuples (lat, lon) for intermediate stops

    def set_destination(self, dest_latitude: float, dest_longitude: float) -> None:
        """Set the final fixed destination (lat, lon)."""
        if not (-90 <= dest_latitude <= 90) or not (-180 <= dest_longitude <= 180):
            raise ValueError("Invalid destination coordinates.")
        self._dest_lat = dest_latitude
        self._dest_lon = dest_longitude

    def add_waypoint(self, lat: float, lon: float) -> None:
        """Add an intermediate waypoint before the final destination."""
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            raise ValueError("Invalid waypoint coordinates.")
        self.waypoints.append((lat, lon))

    def clear_waypoints(self) -> None:
        """Clear all intermediate waypoints."""
        self.waypoints = []

    def get_position(self) -> Tuple[float, float]:
        """
        Get current ship position.

        Returns:
            Tuple of (latitude, longitude).
        """
        return (self.latitude, self.longitude)

    def get_destination(self) -> Optional[Tuple[float, float]]:
        """Get current destination or None if not set."""
        if self._dest_lat is None or self._dest_lon is None:
            return None
        return (self._dest_lat, self._dest_lon)
    
    def get_current_target(self) -> Optional[Tuple[float, float]]:
        """Get the immediate next target (either the first waypoint or the final destination)."""
        if self.waypoints:
            return self.waypoints[0]
        return self.get_destination()

    def update_position(self, time_interval: float = 1.0) -> Tuple[float, float]:
        """
        Move ship toward the next waypoint or destination. Movement depends on speed and
        time_interval. Returns new latitude and longitude.

        Args:
            time_interval: Time step in hours (e.g. 0.1 = 6 minutes, 1.0 = 1 hour).

        Returns:
            Tuple of (new_latitude, new_longitude).
        """
        if time_interval <= 0:
            raise ValueError("Time interval must be positive.")

        target = self.get_current_target()

        # No destination or waypoints: position unchanged
        if target is None:
            return self.get_position()
            
        target_lat, target_lon = target

        # Distance we can travel this step (nautical miles)
        distance_nm = self.speed * time_interval
        dist_to_target = _haversine_nm(
            self.latitude, self.longitude, target_lat, target_lon
        )

        # If we would overshoot or reach the target
        if dist_to_target <= max(0.5, distance_nm):
            self.latitude = target_lat
            self.longitude = target_lon
            
            # If we reached a waypoint, remove it and we're done for this step
            # A more robust system would calculate the remaining distance and keep moving towards the next target,
            # but snapping to the waypoint is fine for this simulation.
            if self.waypoints:
                self.waypoints.pop(0)
                
            return self.get_position()

        # Move toward target: get bearing and apply step
        heading = _bearing_degrees(
            self.latitude, self.longitude, target_lat, target_lon
        )
        heading_rad = math.radians(heading)

        # Approximate degrees per nautical mile at current latitude
        lat_deg_per_nm = 1 / 60.0
        lon_deg_per_nm = 1 / (60.0 * max(0.01, math.cos(math.radians(self.latitude))))

        delta_nm_north = distance_nm * math.cos(heading_rad)
        delta_nm_east = distance_nm * math.sin(heading_rad)

        self.latitude += delta_nm_north * lat_deg_per_nm
        self.longitude += delta_nm_east * lon_deg_per_nm

        # Clamp and wrap
        self.latitude = max(-90, min(90, self.latitude))
        self.longitude = (self.longitude + 540) % 360 - 180

        return (self.latitude, self.longitude)

    def set_speed(self, speed: float) -> None:
        """Set ship speed in knots (must be non-negative)."""
        if speed < 0:
            raise ValueError("Speed must be non-negative.")
        self.speed = speed

    def __repr__(self) -> str:
        dest = ""
        if self._dest_lat is not None and self._dest_lon is not None:
            dest = f", dest=({self._dest_lat:.4f}, {self._dest_lon:.4f})"
        return (
            f"ShipSimulator(lat={self.latitude:.6f}, lon={self.longitude:.6f}, "
            f"speed={self.speed} knots{dest})"
        )
