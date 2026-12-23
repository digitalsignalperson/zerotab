// zerotab: runs browser API calls that the native host sends.
// In:  {id, call: "tabs.move", args: [...]}   Out: {id, result} or {id, error}
// <all_urls> in the manifest is only for tabs.captureVisibleTab (screenshots). There is no
// `scripting` permission, so it cannot read or change page content.
// The call "zerotab.api" lists the functions of each namespace, for completion in Python.
const api = globalThis.browser ?? globalThis.chrome;
const NAMESPACES = ['tabs', 'windows', 'tabGroups', 'bookmarks', 'sessions', 'history'];
let port = null;

function functions() {
  const names = (ns) => Object.keys(api[ns] ?? {}).filter((k) => typeof api[ns][k] === 'function');
  return Object.fromEntries(NAMESPACES.map((ns) => [ns, names(ns)]));
}

async function run({ id, call, args = [] }) {
  try {
    if (call === 'zerotab.api') return { id, result: functions() };
    const [ns, fn, ...rest] = call.split('.');
    if (!NAMESPACES.includes(ns) || rest.length) throw new Error(`not allowed: ${call}`);
    if (typeof api[ns]?.[fn] !== 'function') throw new Error(`this browser has no ${call}`);
    return { id, result: (await api[ns][fn](...args)) ?? null };
  } catch (err) {
    return { id, error: String(err?.message ?? err) };
  }
}

function connect() {
  if (port) return;
  const mine = api.runtime.connectNative('zerotab');
  port = mine;
  mine.onMessage.addListener(async (message) => {
    const reply = await run(message);
    if (port === mine) mine.postMessage(reply);
  });
  mine.onDisconnect.addListener(() => {
    void api.runtime.lastError;
    if (port === mine) port = null; // the alarm connects again
  });
}

// The open port keeps the background alive; the alarm brings it back after a lost host.
api.alarms.create('connect', { periodInMinutes: 0.5 });
api.alarms.onAlarm.addListener(connect);
api.runtime.onStartup.addListener(connect);
api.runtime.onInstalled.addListener(connect);
connect();
