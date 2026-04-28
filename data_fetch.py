import requests
import os
from typing import Dict, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def get_weather(lat: float, lon: float, api_key: Optional[str] = None) -> Dict[str, any]:
    """
    Fetches wind speed and weather condition from OpenWeather API.
    
    Args:
        lat: Latitude coordinate
        lon: Longitude coordinate
        api_key: OpenWeather API key. If not provided, will try to get from 
                 OPENWEATHER_API_KEY environment variable or .env file.
    
    Returns:
        Dictionary with 'wind_speed' (float) and 'condition' (str)
    
    Raises:
        ValueError: If API key is missing or coordinates are invalid
        requests.RequestException: If API request fails
    """
    # Get API key from parameter or environment variable
    if api_key is None:
        api_key = os.getenv('OPENWEATHER_API_KEY')
    
    if not api_key:
        raise ValueError("API key is required. Provide it as parameter or set OPENWEATHER_API_KEY environment variable.")
    
    # Validate coordinates
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        raise ValueError("Latitude and longitude must be numeric values.")
    
    if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        raise ValueError("Invalid coordinates. Latitude must be between -90 and 90, longitude between -180 and 180.")
    
    # OpenWeather API endpoint
    base_url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        'lat': lat,
        'lon': lon,
        'appid': api_key,
        'units': 'metric'  # Use metric units for wind speed (m/s)
    }
    
    try:
        # Make API request
        response = requests.get(base_url, params=params, timeout=10)
        
        # Check for HTTP errors
        response.raise_for_status()
        
        # Parse JSON response
        data = response.json()
        
        # Extract wind speed (in m/s)
        wind_speed = data.get('wind', {}).get('speed', None)
        if wind_speed is None:
            raise ValueError("Wind speed data not available in API response.")
        
        # Extract weather condition (main description)
        weather_condition = None
        if 'weather' in data and len(data['weather']) > 0:
            weather_condition = data['weather'][0].get('main', None)
            # Use description if main is not available
            if weather_condition is None:
                weather_condition = data['weather'][0].get('description', 'Unknown')
        
        if weather_condition is None:
            raise ValueError("Weather condition data not available in API response.")
        
        return {
            "wind_speed": float(wind_speed),
            "condition": str(weather_condition)
        }
        
    except requests.exceptions.Timeout:
        raise requests.RequestException("Request to OpenWeather API timed out.")
    except requests.exceptions.ConnectionError:
        raise requests.RequestException("Failed to connect to OpenWeather API. Check your internet connection.")
    except requests.exceptions.HTTPError as e:
        if response.status_code == 401:
            raise ValueError("Invalid API key. Please check your OpenWeather API key.")
        elif response.status_code == 404:
            raise ValueError("Weather data not found for the given coordinates.")
        else:
            raise requests.RequestException(f"HTTP error {response.status_code}: {response.text}")
    except requests.exceptions.RequestException as e:
        raise requests.RequestException(f"Error fetching weather data: {str(e)}")
    except (KeyError, ValueError, TypeError) as e:
        raise ValueError(f"Error parsing API response: {str(e)}")
