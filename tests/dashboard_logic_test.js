/** Dependency-free dashboard logic checks with a fake DOM; this does not test browser layout.
 * Invoke runDashboardLogicTests(appSource) in a JavaScript runtime and await its result.
 */
/**
 * Exercise the shipped request/render functions against deterministic fake DOM state.
 * @param {string} appSource - Full dashboard/app.js source, including bootstrap marker.
 * @returns {Promise<{checks: number, layout_verified: boolean}>} Passed assertion count.
 * @throws {Error} When a request/render/receipt contract regresses.
 */
async function runDashboardLogicTests(appSource) {
  let checks = 0;
  function check(condition, message) {
    if (!condition) {
      throw new Error(message);
    }
    checks += 1;
  }
  /** Minimal DOM fake; innerHTML writes fail to detect unsafe dynamic rendering. */
  class Element {
    constructor() {
      this.children = [];
      this.dataset = {};
      this.attributes = {};
      this.value = '';
      this.checked = true;
      this.disabled = true;
    }
    get options() {
      return this.children;
    }
    set innerHTML(_value) {
      throw new Error('Unsafe HTML rendering');
    }
    setAttribute(name, value) {
      this.attributes[name] = value;
    }
    replaceChildren() {
      this.children = [];
    }
    append(element) {
      this.children.push(element);
    }
  }
  const elements = new Map();
  const buttons = [new Element(), new Element(), new Element()];
  const document = {
    querySelector(selector) {
      if (!elements.has(selector)) {
        elements.set(selector, new Element());
      }
      return elements.get(selector);
    },
    querySelectorAll() {
      return buttons;
    },
    createElement() {
      return new Element();
    },
    createElementNS() {
      return new Element();
    },
  };
  /** Deterministic signal fake; real timeout/AbortController behavior is not tested. */
  class Controller {
    constructor() {
      this.signal = {};
    }
    abort() {
    }
  }
  let requestCount = 0;
  let fetchResponse;
  const fetch = (...args) => {
    requestCount += 1;
    return fetchResponse(...args);
  };
  // Skip only application bootstrap; test the same request/render functions shipped to browsers.
  const source = appSource.split('// defer guarantees')[0];
  const api = new Function('document', 'fetch', 'setTimeout', 'clearTimeout', 'AbortController',
    `${source}\nreturn { updateState, sendCommand, validateState };`)(
    document, fetch, () => 1, () => {}, Controller,
  );
  const state = {
    time_s: 1, time_scale: 1, completed: 0, total: 1, fault: null, control_enabled: true,
    robot_radius_m: .4, queue: [], zones: {}, commands: {},
    warehouse: { size: [18, 12], nodes: {}, edges: [], racks: [], zones: {}, stations: {} },
    robots: { AMR_01: {
      pose: [0, 0, 0], ground_truth: [0, 0, 0], velocity: [0, 0], age_s: .1,
      uncertainty_m: .02, speed_mps: 0, route: [], payload_kg: 1000,
      source: 'L2', valid: true, state: 'WAITING', task: null, safety: null, cruise: {},
    } },
  };
  let resolvePending;
  fetchResponse = () => new Promise(resolve => {
    resolvePending = resolve;
  });
  const pendingUpdate = api.updateState();
  await api.updateState();
  check(requestCount === 1, 'Polling requests must not overlap');
  resolvePending({ ok: true, status: 200, json: async () => state });
  await pendingUpdate;
  check(document.querySelector('#map').dataset.liveState === 'live', 'Valid state must render live');
  check(buttons.every(button => !button.disabled), 'Live timed state enables controls');
  check(document.querySelector('#rows').children.length === 1, 'Robot row rendered');
  fetchResponse = async () => ({ ok: false, status: 500, json: async () => ({ error: 'Unavailable' }) });
  await api.updateState();
  check(document.querySelector('#map').dataset.liveState === 'stale', 'HTTP failure marks last map stale');
  check(buttons.every(button => button.disabled), 'Stale snapshot disables commands');
  check(document.querySelector('#summary').textContent.includes('Unavailable'), 'HTTP error is visible');
  fetchResponse = async () => ({ ok: true, status: 200, json: async () => ({ robots: {} }) });
  await api.updateState();
  check(buttons.every(button => button.disabled), 'Malformed state never enables commands');
  fetchResponse = async () => ({ ok: true, status: 202, json: async () => ({ command_id: 'job', status: 'QUEUED' }) });
  await api.sendCommand('/api/tasks', { id: 'task' });
  check(document.querySelector('#feedback').textContent === 'QUEUED', '202 is queue acknowledgment only');
  state.commands.job = { status: 'APPLIED' };
  fetchResponse = async () => ({ ok: true, status: 200, json: async () => state });
  await api.updateState();
  check(document.querySelector('#feedback').textContent === 'APPLIED', 'Later receipt shows applied, not completed');
  check(document.querySelector('#map').dataset.liveState === 'live', 'Recovery replaces stale state');
  state.fault = 'TEST_FAULT';
  await api.updateState();
  check(buttons.every(button => button.disabled), 'Latched fault disables operating commands');
  return { checks, layout_verified: false };
}
