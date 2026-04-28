# 🚢 Maritime AI Dashboard

> **Smart Ship Navigation & Logistics Optimization**  
> A real-time, AI-powered maritime operations dashboard built with Python and Streamlit.

---

## 📌 Overview

The **Maritime AI Dashboard** is a comprehensive, single-application platform designed for ship captains and fleet managers. It solves the core problem of fragmented maritime operations — where weather data, route planning, fuel tracking, cargo management, crew compliance, and safety monitoring exist in isolated systems — by unifying all of them into one intelligent, real-time dashboard.

The system uses **machine learning** to predict voyage delays, **graph algorithms** to optimize routes, **physics-based modeling** for fuel estimation, and **Generative AI (Gemini)** to produce actionable captain advisories.

---

## ✨ Features

- 🌊 **Ship Simulation** — Real-time geographic movement using the Haversine formula with dynamic waypoints
- ⛅ **Live Weather Integration** — Wind speed and conditions fetched from OpenWeather API, converted to a 0–100 severity score
- 🤖 **Delay Prediction** — Random Forest model (regressor + classifier) predicts voyage delay hours and major-delay probability
- 🗺️ **Route Optimization** — Dijkstra's algorithm on a NetworkX graph finds the minimum-risk, minimum-cost shipping path
- ⛽ **Fuel & CO₂ Estimation** — Admiralty cube-law formula calculates burn rate, total cost, emissions, and slow-steam savings
- 📦 **Cargo Impact Modeling** — Speed penalty, fuel penalty, and port handling time calculated per cargo type and load factor
- 🔧 **Engine Maintenance Tracker** — 8 components tracked with service/overhaul countdown alerts
- 👥 **MLC 2006 Crew Fatigue Compliance** — Automated watch scheduling and statutory rest-hour violation detection
- 🏴‍☠️ **Piracy Risk Detection** — Route checked against 10 IMB-sourced high-risk zones (Gulf of Aden, Red Sea, Gulf of Guinea, etc.)
- 🔔 **Smart Alert System** — 8 configurable threshold rules with cooldown logic and Gmail SMTP email notifications
- 🧠 **AI Recommendations** — Hybrid decision engine: rule-based logic + Google Gemini API narrative insights
- 🗄️ **Voyage History** — SQLite database with analytics: delay by route, monthly fuel trends, schedule adherence
- 📄 **PDF Report Export** — One-click professional voyage report via ReportLab

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **UI / Frontend** | Streamlit, Plotly |
| **Machine Learning** | scikit-learn (RandomForest), pandas, NumPy, joblib |
| **Route Optimization** | NetworkX (Dijkstra's algorithm) |
| **Geospatial** | Haversine formula (custom implementation) |
| **Weather API** | OpenWeather REST API |
| **AI / LLM** | Google Gemini API (`gemini-2.5-flash`) |
| **Database** | SQLite (via Python `sqlite3`) |
| **PDF Generation** | ReportLab |
| **Email Alerts** | Python `smtplib` (Gmail SMTP) |
| **Config / Secrets** | `python-dotenv` |
| **Sea Routing** | `searoute` library |

---

## ⚙️ Installation

### Prerequisites
- Python 3.9+
- A free [OpenWeather API key](https://openweathermap.org/api)
- A free [Google Gemini API key](https://aistudio.google.com/)
- *(Optional)* Gmail account with an [App Password](https://myaccount.google.com/apppasswords) for email alerts

### Steps

**1. Clone the repository**
```bash
git clone https://github.com/yourusername/maritime-ai-dashboard.git
cd maritime-ai-dashboard
```

**2. Create and activate a virtual environment**
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Configure environment variables**

Create a `.env` file in the project root:
```env
OPENWEATHER_API_KEY=your_openweather_key_here
GEMINI_API_KEY=your_gemini_key_here

# Optional — email alerts
ALERT_EMAIL_FROM=yourgmail@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
ALERT_EMAIL_TO=recipient@example.com
```

**5. Run the application**
```bash
streamlit run dashboard.py
```

The app will open automatically at `http://localhost:8501`.

---

## 🚀 Usage

### Setting Up a Voyage
1. Use the **sidebar** to set the origin port, destination port, vessel type, cargo details, and ship speed
2. The dashboard fetches live weather for the current position automatically
3. Click **Run Simulation** to advance the ship and update all metrics

### Dashboard Tabs

| Tab | What it shows |
|---|---|
| **Main Map** | Live ship position, route, piracy zone overlays, AI recommendation |
| **Fuel & Emissions** | Burn rate, CO₂, voyage cost, slow-steam savings calculator |
| **Cargo & Schedule** | Load factor, speed penalty, full port ETA schedule |
| **Maintenance & Crew** | Engine component status, MLC 2006 fatigue compliance table |
| **Voyage History** | SQLite log, delay analytics, monthly fuel trends |
| **Alerts** | Active rules, triggered alert history, email test button |
| **PDF Export** | Generate and download a full voyage report |

### Saving a Voyage
Click **Save Voyage to History** at any point to persist the current voyage record to the SQLite database for future analytics.

---

## 📁 Project Structure

```
maritime-ai-dashboard/
│
├── dashboard.py            # Main Streamlit app — all UI and tab logic
├── ship_simulator.py       # Haversine-based geographic movement engine
├── data_fetch.py           # OpenWeather API integration
├── data_processing.py      # Distance calculation, weather scoring
├── delay_model.py          # RandomForest delay regressor + classifier
├── route_optimizer.py      # NetworkX graph + Dijkstra route finder
├── fuel_model.py           # Admiralty formula fuel & CO₂ calculator
├── cargo_model.py          # Cargo impact modeling & schedule builder
├── maintenance.py          # Engine hour tracking & MLC 2006 crew fatigue
├── piracy_zones.py         # IMB risk zone data & route intersection check
├── ai_logic.py             # Rule-based decisions + Gemini AI insights
├── alert_system.py         # Threshold rules, history & Gmail SMTP alerts
├── voyage_history.py       # SQLite CRUD + analytics queries
├── pdf_report.py           # ReportLab PDF voyage report generator
│
├── ports.csv               # Port name, coordinates, and region data
├── voyage_history.db       # Auto-created SQLite database
├── requirements.txt        # Python dependencies
└── .env                    # API keys and config (not committed)
```

---

## 📊 Example Output

### Main Dashboard
- **Live map** showing ship position moving along the great-circle route, with colored bounding-box overlays for piracy risk zones (red = critical, orange = high, yellow = moderate)
- **AI Recommendation banner**: one of `Continue Route` / `Alternate Route` / `Hold Position` with a Gemini-generated 3-sentence narrative explanation

### Fuel & Emissions Tab
```
Vessel:         Container Ship @ 18 knots
Distance:       3,200 nm  |  Weather score: 42/100
─────────────────────────────────────────────────
Fuel burn rate: 98.4 t/day
Total fuel:     589 metric tonnes
CO₂ emissions:  1,834 tonnes
Voyage cost:    $353,400
─────────────────────────────────────────────────
Slow steam to 14 kn → saves 214 t fuel / $128,400
                         at cost of +31.2 hours
```

### Delay Prediction
```
Predicted delay:        3.8 hours
Major delay probability: 22%
Recommendation:         Continue Route
```

### Maintenance Alert Example
```
[CRITICAL] Main Engine service overdue by 42 h
[WARNING]  Fire Pump service due in 68 h
[INFO]     Steering Gear major overhaul due in 480 h
```

### MLC 2006 Crew Compliance
```
Name             Rank       Work 7d   Rest 7d   Status
──────────────────────────────────────────────────────
Capt. Singh      Master     56.0 h    112.0 h   ✅ Compliant
Officer Patel    Chief Mate 56.0 h    112.0 h   ✅ Compliant
Engineer Rowe    2nd Eng.   56.0 h    112.0 h   ✅ Compliant
```

---

## 🔮 Future Improvements

- [ ] **AIS Live Tracking** — Replace simulation with real vessel data from MarineTraffic or AISHub API
- [ ] **LSTM Delay Model** — Sequence-based time-series prediction for better accuracy over long voyages
- [ ] **Fleet View** — Multi-vessel monitoring on a single map with status aggregation
- [ ] **Ocean Current Routing** — Integrate Copernicus Marine Service API for current and sea-state aware routing
- [ ] **Digital Twin Engine** — IoT sensor stream integration for real-time engine degradation modeling
- [ ] **Reinforcement Learning** — RL agent to learn optimal speed and route simultaneously
- [ ] **Dynamic Piracy Data** — Replace static IMB zones with live IMB API feed
- [ ] **Docker Deployment** — Containerized build for cloud deployment (AWS / Azure / GCP)
- [ ] **Mobile Companion App** — React Native app for captain's handheld access

---

## 🤝 Contributing

Contributions are welcome! To get started:

1. **Fork** this repository
2. **Create a branch** for your feature
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. **Commit** your changes with a clear message
   ```bash
   git commit -m "Add: brief description of your change"
   ```
4. **Push** to your fork and open a **Pull Request**

### Guidelines
- Follow existing code style (docstrings, type hints, dataclasses)
- Add or update tests if modifying ML models or core calculations
- Do not commit `.env` files or API keys
- Keep PRs focused — one feature or fix per PR

---

## 📄 License

This project is licensed under the **MIT License**.

```
MIT License

Copyright (c) 2024

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
```

---

## 🙏 Acknowledgements

- [IMB Piracy Reporting Centre](https://www.icc-ccs.org/piracy-reporting-centre) — Risk zone data
- [MAN Energy Solutions](https://www.man-es.com/) — Admiralty fuel consumption benchmarks
- [IMO MEPC.1/Circ.684](https://www.imo.org/) — CO₂ emission factor (3.114 t CO₂/t HFO)
- [OpenWeather API](https://openweathermap.org/) — Real-time meteorological data
- [Google Gemini API](https://ai.google.dev/) — Generative AI voyage insights

---

<div align="center">
  <sub>Built for academic submission · CS Final Year Project · MIT License</sub>
</div>
