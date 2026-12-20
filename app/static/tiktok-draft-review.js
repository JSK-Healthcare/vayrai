'use strict';
const form = document.getElementById('draft-review');
const video = form.elements.video, consent = form.elements.consent;
const preview = document.getElementById('preview'), hint = document.getElementById('hint'), send = document.getElementById('send');
let valid = false, sending = false, url;
function refresh() {
  hint.textContent = !valid ? 'Choose and preview a valid MP4, 3–60 seconds, up to 16 MiB.' : !consent.checked ? 'Confirm your rights and consent to send the draft.' : '';
  send.disabled = sending || !valid || !consent.checked;
}
video.onchange = () => {
  valid = false; consent.checked = false;
  if (url) URL.revokeObjectURL(url);
  preview.removeAttribute('src'); preview.load();
  const f = video.files[0];
  if (f && f.type === 'video/mp4' && f.size > 0 && f.size <= 16777216) {
    url = URL.createObjectURL(f); preview.src = url;
  }
  refresh();
};
preview.onloadeddata = () => { valid = preview.videoWidth > 0 && preview.duration >= 3 && preview.duration <= 60; refresh(); };
preview.onerror = () => { valid = false; consent.checked = false; refresh(); };
consent.onchange = refresh;
form.onsubmit = e => {
  refresh(); if (send.disabled) { e.preventDefault(); return; }
  sending = true; send.disabled = true; hint.textContent = 'Sending draft to TikTok. Please keep this tab open.';
};
refresh();
