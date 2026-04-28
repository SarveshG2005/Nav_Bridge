import pandas as pd
from typing import Tuple

from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, accuracy_score
import joblib


def train_delay_model(
    data: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
) -> Tuple[RandomForestRegressor, float]:
    """
    Train a RandomForestRegressor model to predict delay_hours.

    Uses the following features:
        - distance_remaining
        - ship_speed
        - weather_score

    Args:
        data: Pandas DataFrame containing at least the following columns:
              'distance_remaining', 'ship_speed', 'weather_score', 'delay_hours'
        test_size: Proportion of data to use for testing (default 0.2)
        random_state: Random seed for reproducibility (default 42)

    Returns:
        model: Trained RandomForestRegressor model
        mae: Mean Absolute Error on the test set
    """
    required_columns = [
        "distance_remaining",
        "ship_speed",
        "weather_score",
        "delay_hours",
    ]

    missing_cols = [c for c in required_columns if c not in data.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns in data: {missing_cols}")

    # Drop rows with missing values in required columns
    df = data[required_columns].dropna()
    if df.empty:
        raise ValueError("No valid rows after dropping NaNs in required columns.")

    X = df[["distance_remaining", "ship_speed", "weather_score"]]
    y = df["delay_hours"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state
    )

    # Initialize and train the RandomForestRegressor
    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=None,
        min_samples_split=2,
        min_samples_leaf=1,
        random_state=random_state,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)

    # Evaluate using Mean Absolute Error (MAE)
    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)

    return model, mae


def train_delay_classifier(
    data: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
) -> Tuple[RandomForestClassifier, float]:
    """
    Train a RandomForestClassifier model to predict delay_class:
        0 = minor delay, 1 = major delay

    Uses the same feature set as the regressor:
        - distance_remaining
        - ship_speed
        - weather_score

    Args:
        data: Pandas DataFrame containing at least the following columns:
              'distance_remaining', 'ship_speed', 'weather_score', 'delay_class'
        test_size: Proportion of data to use for testing (default 0.2)
        random_state: Random seed for reproducibility (default 42)

    Returns:
        model: Trained RandomForestClassifier model
        accuracy: Classification accuracy on the test set
    """
    required_columns = [
        "distance_remaining",
        "ship_speed",
        "weather_score",
        "delay_class",
    ]

    missing_cols = [c for c in required_columns if c not in data.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns in data: {missing_cols}")

    # Drop rows with missing values in required columns
    df = data[required_columns].dropna()
    if df.empty:
        raise ValueError("No valid rows after dropping NaNs in required columns.")

    X = df[["distance_remaining", "ship_speed", "weather_score"]]
    y = df["delay_class"].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=None,
        min_samples_split=2,
        min_samples_leaf=1,
        random_state=random_state,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)

    return model, accuracy


def predict_delay_probability(
    model: RandomForestClassifier,
    distance_remaining: float,
    ship_speed: float,
    weather_score: float,
) -> float:
    """
    Predict the probability of a major delay (delay_class = 1).

    Args:
        model: Trained RandomForestClassifier for delay_class.
        distance_remaining: Distance to destination in nautical miles.
        ship_speed: Ship speed in knots.
        weather_score: Weather severity score (0-100).

    Returns:
        Probability (0.0–1.0) that the delay will be major (class 1).
    """
    features = [[distance_remaining, ship_speed, weather_score]]
    proba = model.predict_proba(features)[0][1]
    return float(proba)


def save_model(model: RandomForestRegressor, path: str = "delay_model.pkl") -> None:
    """
    Save the trained model to disk using joblib.

    Args:
        model: Trained RandomForestRegressor model
        path: File path to save the model (default 'delay_model.pkl')
    """
    if model is None:
        raise ValueError("Model cannot be None.")

    joblib.dump(model, path)

