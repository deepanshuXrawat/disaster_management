DISASTER MANAGEMENT AND EMERGENCY RESOURCE ALLOCATION SYSTEM

Requirements:
- Python 3.10 or later recommended
- Flask, Pandas, NumPy, Requests

Run on Windows:
1. Extract this ZIP.
2. Open a terminal inside the disaster_management folder.
3. Run: python -m venv venv
4. Run: venv\Scripts\activate
5. Run: pip install -r requirements.txt
6. Run: python app.py
7. Open http://127.0.0.1:5000 in your browser.

Run on Ubuntu/Linux:
1. Open a terminal in the extracted folder.
2. Run: python3 -m venv venv
3. Run: source venv/bin/activate
4. Run: pip install -r requirements.txt
5. Run: python app.py
6. Open http://127.0.0.1:5000 in your browser.

Features:
- Register emergency reports with field validation
- Sort reports by severity
- Track rescue teams
- Allocate food, water and medicine with inventory checks
- Analyse affected population with Pandas and NumPy
- Fetch an example public weather forecast from Open-Meteo
- Download reports as CSV
- Update emergency status

Notes:
- Weather forecast data is not an official disaster alert.
- The emergency queue is in-memory and resets when the app restarts.
- JSON storage is suitable for a classroom prototype, not concurrent production use.
- Debug mode is enabled for local development only.
