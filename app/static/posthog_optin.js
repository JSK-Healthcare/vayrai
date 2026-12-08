/* VAYRAI PostHog analytics: same-origin, opt-in, privacy-minimised.
   This file contains no API key and loads no third-party tracking script.
   The server decides whether to forward a whitelisted event. */
(() => {
  'use strict';
  const allowed = new Set([
    '/', '/assessment', '/subscription', '/growth-director',
    '/growth-director/insights', '/guides/business-automation'
  ]);
  const page = window.location.pathname;
  if (!allowed.has(page)) return;
  fetch('/analytics/track', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {'Content-Type': 'application/json'},
    keepalive: true,
    body: JSON.stringify({page})
  }).catch(() => { /* Analytics must never interrupt the website. */ });
})();
