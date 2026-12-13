"""Local route planner: shows a driving route between two places with
Tesla Supercharger stops roughly every 200 miles along the way.

Uses only free, keyless services:
  - Nominatim (OpenStreetMap) for geocoding
  - OSRM public demo server for routing
  - Open Charge Map for real Tesla Supercharger locations

Run with: python app.py
"""
import math
import os

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

USER_AGENT = "tesla-route-planner/1.0 (local hobby project)"
MILES_BETWEEN_CHARGERS = 200
METERS_PER_MILE = 1609.344
OCM_API_KEY = os.environ.get("OCM_API_KEY", "")


def geocode(place):
    resp = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": place, "format": "json", "limit": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=10,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        return None
    top = results[0]
    return {
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),
        "label": top.get("display_name", place),
    }


def get_route(origin, dest):
    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{origin['lon']},{origin['lat']};{dest['lon']},{dest['lat']}"
    )
    resp = requests.get(
        url,
        params={"overview": "full", "geometries": "geojson"},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        return None
    route = data["routes"][0]
    coords = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
    return {
        "coords": coords,
        "distance_miles": route["distance"] / METERS_PER_MILE,
        "duration_min": route["duration"] / 60,
    }


def haversine_miles(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


def points_every_n_miles(coords, step_miles):
    """Walk the route polyline and return one (lat, lon) at each step_miles mark."""
    marks = []
    next_target = step_miles
    cumulative = 0.0
    for i in range(1, len(coords)):
        seg_dist = haversine_miles(coords[i - 1], coords[i])
        while cumulative + seg_dist >= next_target:
            remaining = next_target - cumulative
            frac = remaining / seg_dist if seg_dist > 0 else 0
            lat = coords[i - 1][0] + frac * (coords[i][0] - coords[i - 1][0])
            lon = coords[i - 1][1] + frac * (coords[i][1] - coords[i - 1][1])
            marks.append({"lat": lat, "lon": lon, "mile_marker": round(next_target)})
            next_target += step_miles
        cumulative += seg_dist
    return marks


def nearest_tesla_charger(lat, lon):
    params = {
        "output": "json",
        "latitude": lat,
        "longitude": lon,
        "distance": 60,
        "distanceunit": "Miles",
        "maxresults": 25,
        "compact": "true",
        "verbose": "false",
    }
    if OCM_API_KEY:
        params["key"] = OCM_API_KEY
    resp = requests.get(
        "https://api.openchargemap.io/v3/poi/",
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=10,
    )
    resp.raise_for_status()
    candidates = resp.json()

    def is_tesla(poi):
        op = (poi.get("OperatorInfo") or {}).get("Title", "") or ""
        if "tesla" in op.lower():
            return True
        for conn in poi.get("Connections") or []:
            conn_type = (conn.get("ConnectionType") or {}).get("Title", "") or ""
            if "tesla" in conn_type.lower():
                return True
        return False

    tesla_candidates = [p for p in candidates if is_tesla(p)]
    pool = tesla_candidates or candidates
    if not pool:
        return None

    best = min(
        pool,
        key=lambda p: haversine_miles((lat, lon), (p["AddressInfo"]["Latitude"], p["AddressInfo"]["Longitude"])),
    )
    addr = best["AddressInfo"]
    return {
        "lat": addr["Latitude"],
        "lon": addr["Longitude"],
        "name": addr.get("Title", "Charging station"),
        "address": ", ".join(
            filter(None, [addr.get("AddressLine1"), addr.get("Town"), addr.get("StateOrProvince")])
        ),
        "is_tesla": bool(tesla_candidates),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/plan")
def plan():
    source_name = request.args.get("source", "").strip()
    dest_name = request.args.get("destination", "").strip()
    if not source_name or not dest_name:
        return jsonify({"error": "Please provide both a source and a destination."}), 400

    source = geocode(source_name)
    if not source:
        return jsonify({"error": f'Could not find location: "{source_name}"'}), 404

    destination = geocode(dest_name)
    if not destination:
        return jsonify({"error": f'Could not find location: "{dest_name}"'}), 404

    route = get_route(source, destination)
    if not route:
        return jsonify({"error": "Could not find a driving route between those two places."}), 404

    marks = points_every_n_miles(route["coords"], MILES_BETWEEN_CHARGERS)
    chargers = []
    for mark in marks:
        charger = nearest_tesla_charger(mark["lat"], mark["lon"])
        if charger:
            charger["mile_marker"] = mark["mile_marker"]
            chargers.append(charger)

    return jsonify(
        {
            "source": source,
            "destination": destination,
            "route": route["coords"],
            "distance_miles": round(route["distance_miles"], 1),
            "duration_min": round(route["duration_min"]),
            "chargers": chargers,
        }
    )


if __name__ == "__main__":
    # Port 5000 clashes with macOS AirPlay Receiver (it also returns a 403
    # for any browser request), so default to 5001 instead.
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=True, port=port)
