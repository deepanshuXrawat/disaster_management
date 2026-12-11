import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)

FILES = {
    "disasters": DATA_DIR / "disasters.json",
    "teams": DATA_DIR / "teams.json",
    "resources": DATA_DIR / "resources.json",
}


def load_data(name):
    """Read a JSON data file, creating an empty list if it does not exist."""
    try:
        path = FILES[name]
        if not path.exists():
            save_data(name, [])
            return []
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError("Stored data must be a list.")
        return data
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as error:
        raise RuntimeError(f"Unable to load {name}: {error}") from error


def save_data(name, data):
    """Save data to JSON storage."""
    try:
        with FILES[name].open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
    except (OSError, TypeError, ValueError, KeyError) as error:
        raise RuntimeError(f"Unable to save {name}: {error}") from error


def validate_report(report):
    """Validate emergency report fields."""
    location = report.get("location", "")
    location_code = report.get("location_code", "").strip().upper()
    contact = report.get("contact", "").strip()
    disaster_type = report.get("disaster_type", "").strip()
    severity = report.get("severity", "").upper()

    if not isinstance(location, str) or not location.strip():
        raise ValueError("Location is required.")
    if not re.fullmatch(r"[A-Z0-9-]{3,15}", location_code):
        raise ValueError("Invalid location code (use 3–15 letters, numbers or hyphens).")
    if not re.fullmatch(r"\+?[0-9]{10,15}", contact):
        raise ValueError("Enter a valid emergency contact number (10–15 digits, optional +).")
    if not disaster_type:
        raise ValueError("Disaster type is required.")
    if severity not in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}:
        raise ValueError("Select a valid emergency priority.")

    try:
        population = int(report.get("population", 0))
    except (TypeError, ValueError) as error:
        raise ValueError("Population must be a whole number.") from error
    if population < 0:
        raise ValueError("Population cannot be negative.")

    return {
        "location": location.strip(),
        "location_code": location_code,
        "contact": contact,
        "population": population,
        "severity": severity,
        "disaster_type": disaster_type,
    }


def priority_reports(reports):
    """Sort reports from highest to lowest severity, stably."""
    rank = {"CRITICAL": 1, "HIGH": 2, "MEDIUM": 3, "LOW": 4}
    return sorted(reports, key=lambda item: rank.get(item.get("severity"), 5))


def allocate_resources(report_id, requested):
    """Validate all requested quantities before changing inventory."""
    reports = load_data("disasters")
    resources = load_data("resources")
    report = next((item for item in reports if item["id"] == report_id), None)

    if report is None:
        raise ValueError("Emergency report not found.")
    if report.get("status") == "Resolved":
        raise ValueError("Cannot allocate resources to a resolved report.")
    if not requested:
        raise ValueError("Enter at least one resource quantity.")

    allowed = {"Food", "Water", "Medicine"}
    resource_map = {item["name"]: item for item in resources}
    clean_request = {}

    for item, quantity in requested.items():
        if item not in allowed:
            raise ValueError("Unsupported resource type.")
        if isinstance(quantity, bool):
            raise ValueError("Quantity must be a non-negative whole number.")
        try:
            amount = int(quantity)
            if str(quantity).strip() != str(amount) and not isinstance(quantity, int):
                # Accept numeric JSON values such as 2.0 only when integral.
                if float(quantity) != amount:
                    raise ValueError
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("Quantity must be a non-negative whole number.") from error
        if amount < 0:
            raise ValueError("Quantity must be a non-negative whole number.")
        clean_request[item] = amount

    for item, amount in clean_request.items():
        if item not in resource_map:
            raise ValueError(f"{item} is unavailable in inventory.")
        if resource_map[item]["available"] < amount:
            raise ValueError(f"Insufficient stock of {item}.")

    # Update inventory and report only after all checks pass.
    for item, amount in clean_request.items():
        resource_map[item]["available"] -= amount
        resource_map[item]["allocated"] += amount
        allocations = report.setdefault("allocations", {})
        allocations[item] = allocations.get(item, 0) + amount

    save_data("resources", resources)
    save_data("disasters", reports)
    return report


def analyse_population(reports):
    """Analyse affected population with Pandas and NumPy."""
    if not reports:
        return {"total_population": 0, "average_population": 0, "by_severity": {}}

    df = pd.DataFrame(reports)
    population = pd.to_numeric(df["population"], errors="raise").to_numpy(dtype=int)
    severity = df["severity"].to_numpy()
    return {
        "total_population": int(np.sum(population)),
        "average_population": round(float(np.mean(population)), 2),
        "by_severity": {
            str(level): int(np.sum(population[severity == level]))
            for level in np.unique(severity)
        },
    }


def generate_resource_report(reports):
    """Total allocated quantities by resource type."""
    totals = {"Food": 0, "Water": 0, "Medicine": 0}
    for report in reports:
        for name, quantity in report.get("allocations", {}).items():
            if name in totals:
                totals[name] += quantity
    return totals
