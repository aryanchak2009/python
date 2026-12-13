# Tesla Route Planner

A local web app that plots a driving route between two places and marks
real Tesla Supercharger stops roughly every 200 miles along the way.

Runs entirely on your laptop. No Google Maps account or API key needed —
it uses free, keyless services:

- **OpenStreetMap / Leaflet** for the map tiles
- **Nominatim** for geocoding addresses/city names
- **OSRM** (public demo server) for the driving route
- **Open Charge Map** for real Tesla Supercharger locations

## Setup

```bash
cd tesla-route-planner
python3 -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

Then open **http://localhost:5001** in your browser.

(Port 5001, not 5000 — on macOS, port 5000 is used by AirPlay Receiver,
which returns a confusing "Access to localhost was denied / HTTP ERROR
403" if you hit it in a browser. You can override the port with
`PORT=5050 python app.py` if 5001 is also taken.)

Type a source and destination (city, address, or zip code — anything
Nominatim can resolve) and click **Plan Route**. The map draws the route,
and a ⚡ marker appears at the nearest real Tesla Supercharger to every
200-mile point along the way.

## Notes / limitations

- The OSRM and Nominatim servers used here are **free public demo
  instances**, meant for light personal use — don't hammer them with
  rapid repeated requests.
- If no Tesla Supercharger is found within ~60 miles of a 200-mile mark,
  the app falls back to the nearest charging station of any network and
  flags it as unconfirmed in the popup/list.
- Open Charge Map works without an API key for light use. For heavier
  use, get a free key at https://openchargemap.org/site/develop/api and
  set it as an environment variable before running:

  ```bash
  export OCM_API_KEY=your_key_here
  ```
