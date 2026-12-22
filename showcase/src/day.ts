import { useSyncExternalStore } from 'react';

/** The forecast day on show. The 3D sea moves it every frame; the page only re-renders once it has settled on a whole day,
 *  so scrubbing or scrolling never makes React redraw the sections below. */
let settled = 14, last = 14, timer = 0;
const subs = new Set<() => void>();

export function showDay(lead: number) {
  const d = Math.round(lead);
  if (d === last) return;
  last = d;
  clearTimeout(timer);
  timer = window.setTimeout(() => { if (settled !== last) { settled = last; subs.forEach((f) => f()); } }, 260);
}
export const useDay = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => settled);
