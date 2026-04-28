from typing import Literal
import os
from google import genai

Recommendation = Literal["alternate_route", "hold_position", "continue_route"]


def recommend_action(
    predicted_delay: float,
    weather_score: float,
    route_risk: float,
    delay_threshold: float = 4.0,
    high_weather_threshold: float = 80.0,
) -> Recommendation:
    """
    Recommend an operational action based on delay, weather, and route risk.

    Logic:
    - If weather_score is very high -> recommend hold.
    - Else if predicted_delay is above threshold or route_risk is high -> alternate route.
    - Otherwise -> continue route.

    Args:
        predicted_delay: Predicted delay in hours.
        weather_score: Weather severity score (0-100, higher = worse).
        route_risk: Route risk score (0-100, higher = riskier).
        delay_threshold: Delay (hours) above which we recommend alternate route.
        high_weather_threshold: Weather score above which we recommend holding.

    Returns:
        Recommendation string: 'alternate_route', 'hold_position', or 'continue_route'.
    """
    # Prioritize safety: extreme weather -> hold position
    if weather_score >= high_weather_threshold:
        return "hold_position"

    # Consider delay and route risk for rerouting
    # Treat route_risk > 70 as high risk by default
    if predicted_delay >= delay_threshold or route_risk >= 70.0:
        return "alternate_route"

    # Default: conditions acceptable, continue on current route
    return "continue_route"


def generate_ai_insight(
    predicted_delay: float,
    weather_score: float,
    weather_condition: str,
    route_risk: float,
    base_action: Recommendation,
    ship_speed: float,
    distance_remaining: float,
) -> str:
    """
    Generate a detailed textual recommendation using the Gemini API.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return (
            "⚠️ Gemini API Key not found. Please add GEMINI_API_KEY to your .env file "
            "to generate detailed AI insights."
        )

    try:
        client = genai.Client(api_key=api_key)
        
        prompt = f"""
        You are an expert maritime logistics AI advisor. Analyze the current ship telemetry and provide 
        concise, actionable operational advice to the captain.

        Current Data:
        - Weather Condition: {weather_condition} (Severity Score: {weather_score:.1f}/100)
        - Route Risk Score: {route_risk:.1f}/100
        - Ship Speed: {ship_speed:.1f} knots
        - Distance Remaining: {distance_remaining:.1f} nm
        - Predicted Delay: {predicted_delay:.1f} hours
        
        Our base algorithmic recommendation is: {base_action.replace('_', ' ').title()}

        Please provide a 3-4 sentence summary of the situation, confirm or suggest adjustments to the base 
        recommendation, and highlight any specific risks the captain should look out for. 
        Keep it professional, maritime-focused, and straight to the point.
        """

        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        return response.text
    except Exception as e:
        return f"❌ Failed to generate AI insight. Error: {str(e)}"

