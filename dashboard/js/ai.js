// Access to Claude through the page's `sample` capability. Resolves null when this view cannot ask Claude.
let p = null;
export function getSample(timeoutMs = 0) {
  if (!p) p = (window.claude?.use ? window.claude.use('sample') : Promise.resolve(null)).catch(() => null);
  if (!timeoutMs) return p;
  return Promise.race([p, new Promise(r => setTimeout(() => r(null), timeoutMs))]);
}
