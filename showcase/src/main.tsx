// Entry chunk stays tiny: React, three.js and the app only load if the device was not routed to Lite.
declare global { interface Window { __kcLite?: boolean } }
if (!window.__kcLite) {
  import('./boot').then((m) => m.start());
}
export {};
