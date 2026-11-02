/** Local dashboard: API requests, synchronized snapshots, SVG rendering and UI events. */

const SVG_NAMESPACE = 'http://www.w3.org/2000/svg';
const STATE_POLL_INTERVAL_MS = 500;
const REQUEST_TIMEOUT_MS = 3000;
const MAP_UNITS_PER_METER = 10;
const MAP_PADDING_UNITS = 10;
const ROBOT_COLORS = ['#41d5e1', '#ffc35c', '#cba4ff'];
const ZONE_COLORS = {
  FREE: '#33c781',
  RESERVED: '#ffbc43',
  OCCUPIED: '#f35b68',
  BLOCKED: '#7c8490',
};

let commandId = null;
let isStateRequestPending = false;

// DOM construction and HTTP requests.

/**
 * Create SVG content without interpreting labels as HTML.
 * @param {string} tag - SVG element name.
 * @param {Object<string, string|number>} attributes - Serialized SVG attributes.
 * @param {string|number} [label] - Optional textContent label.
 * @returns {SVGElement} Detached element for the caller to append.
 */
function createSvgElement(tag, attributes, label) {
  const element = document.createElementNS(SVG_NAMESPACE, tag);

  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name, value);
  }

  if (label !== undefined) {
    element.textContent = label;
  }

  return element;
}

/**
 * Request JSON with a finite timeout; distinguish HTTP errors from invalid data.
 * @param {string} path - Same-origin API path.
 * @param {RequestInit} options - Fetch options; the request owns its timeout signal.
 * @returns {Promise<object>} Decoded successful response.
 * @throws {Error} On HTTP failure, timeout, network failure or malformed JSON.
 */
async function requestJson(path, options = {}) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(path, { ...options, signal: controller.signal });

    let body;

    try {
      body = await response.json();
    } catch {
      throw new Error(`Phản hồi JSON không hợp lệ (HTTP ${response.status})`);
    }

    if (!response.ok) {
      throw new Error(body.error || `HTTP ${response.status}`);
    }

    return body;
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Validate fields consumed by renderers before replacing a confirmed live snapshot.
 * @param {object} state - Backend snapshot with simulation timestamps and world poses.
 * @returns {void} Returns normally only when consumed fields are valid.
 * @throws {Error} If consumed fields are missing, malformed or nonfinite.
 */
function validateState(state) {
  if (!state || !state.warehouse || !state.robots || !state.zones
      || !Number.isFinite(state.time_s) || !Number.isFinite(state.time_scale)
      || !Array.isArray(state.warehouse.size) || state.warehouse.size.length !== 2
      || !state.warehouse.size.every(value => Number.isFinite(value) && value > 0)
      || !Number.isFinite(state.robot_radius_m) || state.robot_radius_m <= 0) {
    throw new Error('Snapshot chưa sẵn sàng hoặc sai cấu trúc');
  }

  for (const robotState of Object.values(state.robots)) {
    if (!Array.isArray(robotState.pose) || robotState.pose.length !== 3
        || !robotState.pose.every(Number.isFinite)
        || !Array.isArray(robotState.velocity) || !robotState.velocity.every(Number.isFinite)
        || !Number.isFinite(robotState.age_s) || !Number.isFinite(robotState.uncertainty_m)
        || !Number.isFinite(robotState.speed_mps) || !Array.isArray(robotState.route)) {
      throw new Error('Dữ liệu robot không hợp lệ');
    }
  }
}

// Rendering: selectors and API field names remain synchronized with index.html.

/**
 * Reconcile select options while preserving the user's selection when possible.
 * @param {string} selector - Existing select element selector.
 * @param {string[]} values - Ordered available robot/station identifiers.
 * @returns {void} Replaces options only when the available identities change.
 */
function renderOptions(selector, values) {
  const select = document.querySelector(selector);
  const existingValues = Array.from(select.options, option => option.value);

  if (JSON.stringify(existingValues) === JSON.stringify(values)) {
    return;
  }

  const selectedValue = select.value;
  select.replaceChildren();

  for (const value of values) {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = value;
    select.append(option);
  }

  if (values.includes(selectedValue)) {
    select.value = selectedValue;
  }
}

/**
 * Enable or disable dispatch/pause/resume controls together.
 * @param {boolean} isAvailable - True only for a confirmed live controllable fleet.
 * @returns {void} Mutates button disabled properties.
 */
function setControlAvailability(isAvailable) {
  for (const button of document.querySelectorAll('#dispatch button')) {
    button.disabled = !isAvailable;
  }
}

/**
 * Render world XY in SVG units. SVG y points down, so world y is negated.
 * @param {object} state - Validated snapshot; estimates and optional truth are distinct.
 * @returns {void}
 */
function renderMap(state) {
  const map = document.querySelector('#map');
  const warehouse = state.warehouse;
  const scale = MAP_UNITS_PER_METER;
  const [width, height] = warehouse.size.map(value => value * scale);

  map.setAttribute('viewBox', [
    -width / 2 - MAP_PADDING_UNITS, -height / 2 - MAP_PADDING_UNITS,
    width + 2 * MAP_PADDING_UNITS, height + 2 * MAP_PADDING_UNITS,
  ].join(' '));

  map.replaceChildren();
  map.append(createSvgElement('rect', {
    x: -width / 2, y: -height / 2, width, height,
    fill: 'none', stroke: '#688092', 'stroke-width': 1,
  }));

  for (const edge of warehouse.edges) {
    const source = warehouse.nodes[edge.from];
    const target = warehouse.nodes[edge.to];
    map.append(createSvgElement('line', {
      x1: source.x * scale, y1: -source.y * scale,
      x2: target.x * scale, y2: -target.y * scale,
      stroke: '#354e61', 'stroke-width': 1,
    }));
  }

  for (const rack of warehouse.racks) {
    map.append(createSvgElement('rect', {
      x: (rack.x - rack.size[0] / 2) * scale,
      y: -(rack.y + rack.size[1] / 2) * scale,
      width: rack.size[0] * scale, height: rack.size[1] * scale,
      fill: '#667c8e', rx: 1,
    }));

    map.append(createSvgElement('text', {
      x: rack.x * scale, y: -rack.y * scale, fill: 'white', 'text-anchor': 'middle',
    }, rack.id));
  }

  for (const [zoneId, zone] of Object.entries(warehouse.zones)) {
    const zoneState = state.zones[zoneId]?.state || 'FREE';
    map.append(createSvgElement('rect', {
      x: (zone.x - zone.half_size) * scale, y: -(zone.y + zone.half_size) * scale,
      width: 2 * zone.half_size * scale, height: 2 * zone.half_size * scale,
      fill: ZONE_COLORS[zoneState], opacity: 0.25,
    }));

    map.append(createSvgElement('text', {
      x: zone.x * scale, y: -zone.y * scale - 6,
      fill: ZONE_COLORS[zoneState], 'text-anchor': 'middle',
    }, zoneId));
  }

  for (const [stationName, nodeId] of Object.entries(warehouse.stations)) {
    const position = warehouse.nodes[nodeId];

    map.append(createSvgElement('text', {
      x: position.x * scale, y: -position.y * scale + 7,
      fill: '#b8d2e6', 'text-anchor': 'middle',
    }, stationName));
  }

  const robots = Object.entries(state.robots);

  if (document.querySelector('#routes').checked) {
    robots.forEach(([, robotState], index) => {
      if (!robotState.task) {
        return;
      }

      const points = robotState.route.map(nodeId => warehouse.nodes[nodeId])
        .filter(Boolean).map(position => `${position.x * scale},${-position.y * scale}`).join(' ');
      map.append(createSvgElement('polyline', {
        points, fill: 'none', stroke: ROBOT_COLORS[index % ROBOT_COLORS.length],
        'stroke-width': 0.7, 'stroke-dasharray': '2 1', opacity: 0.6,
      }));
    });
  }

  robots.forEach(([robotId, robotState], index) => {
    if (document.querySelector('#distances').checked && robotState.speed_mps > 0.01
        && robotState.cruise?.d_safety_m != null) {
      const travelTimeS = robotState.cruise.d_safety_m / robotState.speed_mps;
      map.append(createSvgElement('line', {
        x1: robotState.pose[0] * scale, y1: -robotState.pose[1] * scale,
        x2: (robotState.pose[0] + robotState.velocity[0] * travelTimeS) * scale,
        y2: -(robotState.pose[1] + robotState.velocity[1] * travelTimeS) * scale,
        stroke: '#ff9977', 'stroke-width': 1, 'stroke-dasharray': '1 1',
      }));
    }

    const radius = state.robot_radius_m * scale;

    if (document.querySelector('#truth').checked && robotState.ground_truth) {
      map.append(createSvgElement('circle', {
        cx: robotState.ground_truth[0] * scale, cy: -robotState.ground_truth[1] * scale,
        r: radius, fill: 'none', stroke: '#fff', 'stroke-dasharray': '1 1',
      }));
    }

    map.append(createSvgElement('circle', {
      cx: robotState.pose[0] * scale, cy: -robotState.pose[1] * scale, r: radius,
      fill: robotState.state === 'FAULT' ? '#f66' : ROBOT_COLORS[index % ROBOT_COLORS.length],
    }));

    map.append(createSvgElement('text', {
      x: robotState.pose[0] * scale, y: -robotState.pose[1] * scale - 4,
      fill: 'white', 'text-anchor': 'middle',
    }, robotId));
  });
}

/**
 * Publish a validated snapshot into map, table, queue and command feedback.
 * @param {object} state - Backend state; world poses use meters/radians and time_s
 *   uses simulation seconds. Receipt APPLIED is separate from task completion.
 * @returns {void} Marks the rendered snapshot live after all renderers finish.
 */
function renderState(state) {
  document.querySelector('#summary').textContent =
    `Thời gian mô phỏng: ${state.time_s.toFixed(1)} s · Hoàn thành: ${state.completed}/${state.total}`
    + ` · Nhịp điều phối: ${state.time_scale.toFixed(2)}` + (state.fault ? ` · FAULT: ${state.fault}` : '');

  renderOptions('#robot', Object.keys(state.robots));
  renderOptions('#station', Object.keys(state.warehouse.stations));
  setControlAvailability(state.control_enabled && !state.fault);

  if (commandId && state.commands?.[commandId]) {
    const receipt = state.commands[commandId];
    document.querySelector('#feedback').textContent = receipt.status + (receipt.error ? `: ${receipt.error}` : '');
  }

  renderMap(state);

  const rows = document.querySelector('#rows');
  rows.replaceChildren();

  for (const [robotId, robotState] of Object.entries(state.robots)) {
    const cruise = robotState.cruise;
    const rowValues = [
      robotId, robotState.safety || robotState.state, robotState.task || '—',
      `${robotState.speed_mps.toFixed(2)} m/s / ${robotState.payload_kg} kg`,
      cruise?.d_safety_m != null ? `${cruise.d_safety_m.toFixed(2)} / ${cruise.gap_m.toFixed(2)} m` : '—',
      `${robotState.source} · ${robotState.age_s.toFixed(2)} s · ±${robotState.uncertainty_m.toFixed(2)} m`
        + (robotState.valid ? '' : ' INVALID'),
    ];

    const row = document.createElement('tr');

    for (const value of rowValues) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    }

    rows.append(row);
  }

  document.querySelector('#queue').textContent = 'Hàng đợi: '
    + ((state.queue || []).map(task => `${task.robot} → ${task.stops.join(' → ')}`).join(' | ') || 'Trống');

  document.querySelector('#zones').textContent = Object.keys(state.warehouse.zones)
    .map(zoneId => `${zoneId}: ${state.zones[zoneId]?.state || 'FREE'} (${state.zones[zoneId]?.owner || '—'})`).join(' · ');

  document.querySelector('#summary').dataset.liveState = 'live';
  document.querySelector('#map').dataset.liveState = 'live';
}

// State refresh and command submission.

/**
 * Refresh state once; concurrent calls return without starting another request.
 * @returns {Promise<void>} Handles request/render failure by marking the last map
 *   stale and disabling controls. A later valid response restores live state.
 */
async function updateState() {
  if (isStateRequestPending) {
    return;
  }

  isStateRequestPending = true;

  try {
    const state = await requestJson('/api/state');

    validateState(state);
    renderState(state);
  } catch (error) {
    document.querySelector('#summary').textContent = `Dữ liệu cũ / mất kết nối: ${error.message}`;
    document.querySelector('#summary').dataset.liveState = 'stale';
    document.querySelector('#map').dataset.liveState = 'stale';
    setControlAvailability(false);
  } finally {
    isStateRequestPending = false;
  }
}

/**
 * HTTP 202 means QUEUED; a later state receipt confirms APPLIED or REJECTED.
 * @param {string} path - Command endpoint.
 * @param {object} body - Backend field names are preserved at the API boundary.
 * @returns {Promise<void>} Updates feedback; failures do not imply application.
 */
async function sendCommand(path, body) {
  try {
    const receipt = await requestJson(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });

    if (typeof receipt.command_id !== 'string' || receipt.status !== 'QUEUED') {
      throw new Error('Receipt không hợp lệ');
    }

    commandId = receipt.command_id;
    document.querySelector('#feedback').textContent = 'QUEUED';
  } catch (error) {
    document.querySelector('#feedback').textContent = `Yêu cầu thất bại: ${error.message}`;
  }
}

// defer guarantees that the form and map exist before event registration.
document.querySelector('#dispatch').addEventListener('submit', event => {
  event.preventDefault();

  sendCommand('/api/tasks', {
    id: `UI-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
    robot: document.querySelector('#robot').value,
    stops: [document.querySelector('#station').value],
    payload_kg: Number(document.querySelector('#payload').value),
  });
});

document.querySelector('#pause').addEventListener(
  'click',
  () => sendCommand('/api/pause', { paused: true }),
);
document.querySelector('#resume').addEventListener(
  'click',
  () => sendCommand('/api/pause', { paused: false }),
);

setInterval(updateState, STATE_POLL_INTERVAL_MS);
updateState();
