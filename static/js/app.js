const form = document.querySelector("#trip-form");
const errorNode = document.querySelector("#form-error");
const summaryCards = document.querySelector("#summary-cards");
const stopsList = document.querySelector("#stops-list");

const map = L.map("map", { scrollWheelZoom: false }).setView([39.5, -98.35], 4);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

let routeLayer = null;
let stopMarkers = [];

function renderSummary(payload) {
  summaryCards.innerHTML = `
    <article class="summary-card">
      <h3>Distance</h3>
      <strong>${payload.route.distance_miles.toFixed(1)} mi</strong>
      <p>Driving duration: ${payload.route.duration_minutes.toFixed(0)} minutes</p>
    </article>
    <article class="summary-card">
      <h3>Total Fuel Spend</h3>
      <strong>$${payload.fuel_plan.total_cost_usd.toFixed(2)}</strong>
      <p>Purchased gallons: ${payload.fuel_plan.total_gallons.toFixed(2)}</p>
    </article>
    <article class="summary-card">
      <h3>Fuel Stops</h3>
      <strong>${payload.fuel_plan.stops.length}</strong>
      <p>Vehicle MPG: ${payload.vehicle.mpg} | Tank range: ${payload.vehicle.tank_range_miles} mi</p>
    </article>
  `;
}

function renderStops(payload) {
  if (!payload.fuel_plan.stops.length) {
    stopsList.innerHTML = `
      <article class="stop-card muted">
        <h3>No stops needed</h3>
        <p>The trip fits inside the available starting range.</p>
      </article>
    `;
    return;
  }

  stopsList.innerHTML = payload.fuel_plan.stops.map((stop) => `
    <article class="stop-card">
      <h3>${stop.name}</h3>
      <p>${stop.address}, ${stop.city}, ${stop.state}</p>
      <p class="stop-meta">Route mile ${stop.route_mile.toFixed(1)} | ${stop.detour_miles.toFixed(1)} mi off route</p>
      <p class="stop-meta">$${stop.price_per_gallon.toFixed(3)}/gal | Buy ${stop.gallons_to_buy.toFixed(2)} gal | Spend $${stop.cost_usd.toFixed(2)}</p>
    </article>
  `).join("");
}

function renderMap(payload) {
  if (routeLayer) {
    routeLayer.remove();
  }
  stopMarkers.forEach((marker) => marker.remove());
  stopMarkers = [];

  routeLayer = L.geoJSON(payload.route.geojson, {
    style: { color: "#8f2d16", weight: 5, opacity: 0.9 },
  }).addTo(map);

  payload.fuel_plan.stops.forEach((stop) => {
    const marker = L.circleMarker([stop.location.lat, stop.location.lon], {
      radius: 7,
      color: "#d9672f",
      fillColor: "#ffcf8c",
      fillOpacity: 1,
      weight: 2,
    }).addTo(map);
    marker.bindPopup(`
      <strong>${stop.name}</strong><br>
      ${stop.city}, ${stop.state}<br>
      $${stop.price_per_gallon.toFixed(3)}/gal
    `);
    stopMarkers.push(marker);
  });

  map.fitBounds(routeLayer.getBounds(), { padding: [20, 20] });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorNode.hidden = true;
  errorNode.textContent = "";

  const formData = new FormData(form);
  const payload = Object.fromEntries(formData.entries());
  payload.tank_range_miles = Number(payload.tank_range_miles);
  payload.mpg = Number(payload.mpg);
  payload.starting_fuel_percent = Number(payload.starting_fuel_percent);

  try {
    const response = await fetch("/api/v1/trips/plan/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "Trip planning failed.");
    }
    renderSummary(data);
    renderStops(data);
    renderMap(data);
  } catch (error) {
    errorNode.hidden = false;
    errorNode.textContent = error.message;
  }
});

