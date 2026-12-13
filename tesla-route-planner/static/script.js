const map = L.map("map").setView([39.5, -98.35], 4);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors",
  maxZoom: 19,
}).addTo(map);

let routeLayer = null;
let markerLayer = L.layerGroup().addTo(map);

const teslaIcon = L.divIcon({
  className: "tesla-marker",
  html: "⚡",
  iconSize: [28, 28],
});

const form = document.getElementById("plan-form");
const statusEl = document.getElementById("status");
const planBtn = document.getElementById("plan-btn");
const summaryEl = document.getElementById("summary");
const chargerListEl = document.getElementById("charger-list");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const source = document.getElementById("source").value.trim();
  const destination = document.getElementById("destination").value.trim();

  statusEl.textContent = "";
  planBtn.disabled = true;
  planBtn.textContent = "Planning…";

  try {
    const res = await fetch(
      `/api/plan?source=${encodeURIComponent(source)}&destination=${encodeURIComponent(destination)}`
    );
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || "Something went wrong.");
    }

    renderRoute(data);
  } catch (err) {
    statusEl.textContent = err.message;
    summaryEl.classList.add("hidden");
  } finally {
    planBtn.disabled = false;
    planBtn.textContent = "Plan Route";
  }
});

function renderRoute(data) {
  markerLayer.clearLayers();
  if (routeLayer) map.removeLayer(routeLayer);

  const latlngs = data.route.map(([lat, lon]) => [lat, lon]);
  routeLayer = L.polyline(latlngs, { color: "#cc0000", weight: 4 }).addTo(map);
  map.fitBounds(routeLayer.getBounds(), { padding: [30, 30] });

  L.marker([data.source.lat, data.source.lon])
    .addTo(markerLayer)
    .bindPopup(`<b>Start:</b> ${data.source.label}`);
  L.marker([data.destination.lat, data.destination.lon])
    .addTo(markerLayer)
    .bindPopup(`<b>Destination:</b> ${data.destination.label}`);

  data.chargers.forEach((c) => {
    L.marker([c.lat, c.lon], { icon: teslaIcon })
      .addTo(markerLayer)
      .bindPopup(
        `<b>Mile ${c.mile_marker}:</b> ${c.name}<br>${c.address || ""}` +
          (c.is_tesla ? "" : "<br><i>No Tesla Supercharger found nearby — showing nearest charger</i>")
      );
  });

  document.getElementById("stat-distance").textContent = data.distance_miles;
  document.getElementById("stat-duration").textContent = formatDuration(data.duration_min);
  document.getElementById("stat-stops").textContent = data.chargers.length;
  summaryEl.classList.remove("hidden");

  chargerListEl.innerHTML = "";
  if (data.chargers.length === 0) {
    const li = document.createElement("li");
    li.textContent = "No charging stops needed — this route is under 200 miles.";
    chargerListEl.appendChild(li);
  } else {
    data.chargers.forEach((c) => {
      const li = document.createElement("li");
      li.innerHTML = `
        <span class="mile">mi ${c.mile_marker}</span>
        <span class="name">${c.name}</span><br>
        <span class="addr">${c.address || ""}</span>
        ${c.is_tesla ? "" : '<br><span class="fallback-note">Nearest charger (not confirmed Tesla)</span>'}
      `;
      chargerListEl.appendChild(li);
    });
  }
}

function formatDuration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}
