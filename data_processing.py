import math
from typing import Dict, Any


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance between two points on Earth using Haversine formula.
    
    Args:
        lat1: Latitude of first point in degrees
        lon1: Longitude of first point in degrees
        lat2: Latitude of second point in degrees
        lon2: Longitude of second point in degrees
    
    Returns:
        Distance in nautical miles
    """
    # Convert latitude and longitude from degrees to radians
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    # Haversine formula
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    # Earth radius in nautical miles (1 nautical mile = 1 minute of arc)
    # Earth radius ≈ 3440.065 nautical miles
    earth_radius_nm = 3440.065
    
    distance_nm = earth_radius_nm * c
    
    return distance_nm


def calculate_weather_score(wind_speed: float) -> float:
    """
    Calculate weather severity score based on wind speed.
    Higher wind speed = higher risk score.
    
    Args:
        wind_speed: Wind speed in m/s
    
    Returns:
        Weather severity score (0-100 scale, where higher is more severe)
    """
    # Wind speed thresholds (in m/s) for different severity levels
    # Based on Beaufort scale and maritime risk assessment:
    # 0-5 m/s: Light (score 0-20)
    # 5-10 m/s: Moderate (score 20-50)
    # 10-15 m/s: Fresh (score 50-70)
    # 15-20 m/s: Strong (score 70-85)
    # 20+ m/s: Severe (score 85-100)
    
    if wind_speed < 0:
        wind_speed = 0
    
    if wind_speed < 5:
        # Light winds: linear scale from 0-20
        score = (wind_speed / 5) * 20
    elif wind_speed < 10:
        # Moderate winds: linear scale from 20-50
        score = 20 + ((wind_speed - 5) / 5) * 30
    elif wind_speed < 15:
        # Fresh winds: linear scale from 50-70
        score = 50 + ((wind_speed - 10) / 5) * 20
    elif wind_speed < 20:
        # Strong winds: linear scale from 70-85
        score = 70 + ((wind_speed - 15) / 5) * 15
    else:
        # Severe winds: linear scale from 85-100, capped at 100
        score = 85 + min(((wind_speed - 20) / 10) * 15, 15)
        score = min(score, 100)
    
    return round(score, 2)


def process_data(ship_data: Dict[str, Any], weather_data: Dict[str, Any]) -> Dict[str, float]:
    """
    Process ship and weather data to calculate distance remaining and weather severity score.
    
    Args:
        ship_data: Dictionary containing ship information. Expected keys:
                   - 'current_lat': Current latitude
                   - 'current_lon': Current longitude
                   - 'dest_lat': Destination latitude
                   - 'dest_lon': Destination longitude
        weather_data: Dictionary containing weather information. Expected keys:
                      - 'wind_speed': Wind speed in m/s (from get_weather function)
                      - 'condition': Weather condition (optional, not used in calculation)
    
    Returns:
        Dictionary with:
        - 'distance_remaining': Distance to destination in nautical miles
        - 'weather_score': Weather severity score (0-100, higher is more severe)
    
    Raises:
        ValueError: If required keys are missing or values are invalid
    """
    # Validate ship_data
    required_ship_keys = ['current_lat', 'current_lon', 'dest_lat', 'dest_lon']
    for key in required_ship_keys:
        if key not in ship_data:
            raise ValueError(f"Missing required key '{key}' in ship_data.")
    
    # Extract ship coordinates
    current_lat = ship_data['current_lat']
    current_lon = ship_data['current_lon']
    dest_lat = ship_data['dest_lat']
    dest_lon = ship_data['dest_lon']
    
    # Validate coordinates
    if not all(isinstance(coord, (int, float)) for coord in [current_lat, current_lon, dest_lat, dest_lon]):
        raise ValueError("All coordinates must be numeric values.")
    
    if not (-90 <= current_lat <= 90) or not (-90 <= dest_lat <= 90):
        raise ValueError("Latitude values must be between -90 and 90 degrees.")
    if not (-180 <= current_lon <= 180) or not (-180 <= dest_lon <= 180):
        raise ValueError("Longitude values must be between -180 and 180 degrees.")
    
    # Validate weather_data
    if 'wind_speed' not in weather_data:
        raise ValueError("Missing required key 'wind_speed' in weather_data.")
    
    wind_speed = weather_data['wind_speed']
    if not isinstance(wind_speed, (int, float)):
        raise ValueError("Wind speed must be a numeric value.")
    if wind_speed < 0:
        raise ValueError("Wind speed cannot be negative.")
    
    # Calculate distance remaining using Haversine formula
    distance_remaining = haversine_distance(
        current_lat, current_lon,
        dest_lat, dest_lon
    )
    
    # Calculate weather severity score
    weather_score = calculate_weather_score(wind_speed)
    
    return {
        'distance_remaining': round(distance_remaining, 2),
        'weather_score': weather_score
    }
