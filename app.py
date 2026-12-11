from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import requests
from flask import Flask, Response, jsonify, render_template, request

from data_handler import (
    allocate_resources,
    analyse_population,
    generate_resource_report,
    load_data,
    priority_reports,
    save_data,
    validate_report,
)

app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

# In-memory queue for newly submitted emergency IDs (resets when app restarts).
emergency_queue = deque()


def initialise_data():
    DATA_DIR.mkdir(exist_ok=True)
    for name in ("disasters", "teams", "resources"):
        path = DATA_DIR / f"{name}.json"
        if not path.exists():
            save_data(name, [])

    if not load_data("resources"):
        save_data("resources", [
            {"name": "Food", "available": 1000, "allocated": 0},
            {"name": "Water", "available": 2000, "allocated": 0},
            {"name": "Medicine", "available": 500, "allocated": 0},
        ])
    if not load_data("teams"):
        save_data("teams", [
            {"id": "TEAM-001", "name": "Rescue Team Alpha",
             "location": "North Zone", "status": "Available"},
            {"id": "TEAM-002", "name": "Medical Team Beta",
             "location": "Central Zone", "status": "Available"},
        ])


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/dashboard")
def dashboard():
    try:
        reports = load_data("disasters")
        teams = load_data("teams")
        resources = load_data("resources")
        return jsonify({
            "reports": priority_reports(reports),
            "teams": teams,
            "resources": resources,
            "population": analyse_population(reports),
            "allocation_summary": generate_resource_report(reports),
            "total_reports": len(reports),
            "active_reports": sum(r.get("status") != "Resolved" for r in reports),
            "available_teams": sum(t.get("status") == "Available" for t in teams),
            "queue_size": len(emergency_queue),
        })
    except (RuntimeError, ValueError, KeyError) as error:
        app.logger.exception("Dashboard error")
        return jsonify({"error": str(error)}), 500


@app.route("/api/reports", methods=["POST"])
def create_report():
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid request data."}), 400

        validated = validate_report(payload)
        reports = load_data("disasters")
        report = {
            "id": "DIS-" + uuid4().hex[:8].upper(),
            **validated,
            "status": "Pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "allocations": {},
        }
        reports.append(report)
        save_data("disasters", reports)
        emergency_queue.append(report["id"])
        return jsonify({
            "message": "Emergency report created successfully.",
            "report": report,
        }), 201
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except RuntimeError as error:
        app.logger.exception("Could not save report")
        return jsonify({"error": str(error)}), 500


@app.route("/api/allocate/<report_id>", methods=["POST"])
def allocate(report_id):
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid allocation request."}), 400
        report = allocate_resources(report_id, payload)
        return jsonify({"message": "Resources allocated successfully.", "report": report})
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except RuntimeError as error:
        app.logger.exception("Allocation error")
        return jsonify({"error": str(error)}), 500


@app.route("/api/reports/<report_id>/status", methods=["PATCH"])
def update_status(report_id):
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid request data."}), 400
        status = payload.get("status")
        if status not in {"Pending", "In Progress", "Resolved"}:
            return jsonify({"error": "Invalid emergency status."}), 400

        reports = load_data("disasters")
        report = next((item for item in reports if item["id"] == report_id), None)
        if report is None:
            return jsonify({"error": "Report not found."}), 404

        report["status"] = status
        save_data("disasters", reports)
        return jsonify({"message": "Emergency status updated.", "report": report})
    except RuntimeError as error:
        app.logger.exception("Status update error")
        return jsonify({"error": str(error)}), 500


@app.route("/api/teams", methods=["POST"])
def create_team():
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid request data."}), 400
        name = payload.get("name", "")
        location = payload.get("location", "")
        if not isinstance(name, str) or not name.strip():
            return jsonify({"error": "Team name is required."}), 400
        if not isinstance(location, str) or not location.strip():
            return jsonify({"error": "Team location is required."}), 400

        teams = load_data("teams")
        team = {
            "id": "TEAM-" + uuid4().hex[:6].upper(),
            "name": name.strip(),
            "location": location.strip(),
            "status": "Available",
        }
        teams.append(team)
        save_data("teams", teams)
        return jsonify({"message": "Rescue team registered.", "team": team}), 201
    except RuntimeError as error:
        app.logger.exception("Team registration error")
        return jsonify({"error": str(error)}), 500


@app.route("/api/alerts")
def alerts():
    """Example public forecast; this is not an official disaster alert."""
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": 30.3165,
                "longitude": 78.0322,
                "daily": "weather_code,precipitation_probability_max",
                "forecast_days": 1,
                "timezone": "Asia/Kolkata",
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        return jsonify({
            "source": "Open-Meteo",
            "forecast": data.get("daily", {}),
            "note": "Forecast information is not an official emergency alert.",
        })
    except (requests.RequestException, ValueError) as error:
        app.logger.warning("Weather service unavailable: %s", error)
        return jsonify({"error": "Weather information is temporarily unavailable."}), 502


@app.route("/api/report.csv")
def download_report():
    try:
        import io
        import pandas as pd

        reports = load_data("disasters")
        output = io.StringIO()
        pd.DataFrame(reports).to_csv(output, index=False)
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=disaster_report.csv"},
        )
    except (RuntimeError, ValueError, OSError) as error:
        app.logger.exception("CSV report error")
        return jsonify({"error": str(error)}), 500


if __name__ == "__main__":
    initialise_data()
    # Debug mode is suitable only for local development.
    app.run(debug=True)
