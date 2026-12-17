'use strict';
const el = id => document.getElementById(id);
const form = el('review'), fields = form.elements, preview = el('preview');
let url, valid = false, sending = false;
function refresh() {
  const commercial = fields.commercial.checked;
  el('brands').hidden = !commercial;
  if (!commercial) fields.brand.checked = fields.partner.checked = false;
  fields.partner.disabled = fields.privacy.value === 'SELF_ONLY';
  fields.privacy.querySelector('[value="SELF_ONLY"]').disabled = fields.partner.checked;
  el('paid').hidden = !fields.partner.checked;
  el('label').textContent = fields.partner.checked ? 'Your video will be labeled as Paid partnership.' :
      fields.brand.checked ? 'Your video will be labeled as Promotional content.' : '';
  const hint = !valid ? 'Choose a playable MP4 within the size and duration limits.' :
      fields.partner.checked ? 'Branded content requires a non-private audience.' :
      commercial && !fields.brand.checked ? 'Choose the brand this video promotes.' :
      !fields.privacy.value ? 'Select an audience.' :
      !fields.consent.checked ? 'Review your choices and authorise the upload.' : '';
  el('hint').textContent = hint;
  el('send').disabled = sending || !!hint;
}
fields.video.onchange = () => {
  valid = false;
  if (url) URL.revokeObjectURL(url);
  preview.removeAttribute('src');
  preview.load();
  const f = fields.video.files[0];
  if (f && f.type === 'video/mp4' && f.size <= 16777216) {
    url = URL.createObjectURL(f);
    preview.src = url;
  }
  refresh();
};
preview.onloadeddata = () => {
  valid = preview.videoWidth > 0 && preview.duration >= 3 && preview.duration <= Number(preview.dataset.limit);
  refresh();
};
preview.onerror = () => { valid = false; refresh(); };
form.oninput = e => {
  if (e.target !== fields.consent) fields.consent.checked = false;
  refresh();
};
form.onsubmit = e => {
  refresh();
  if (el('send').disabled) { e.preventDefault(); return; }
  sending = true;
  el('send').disabled = true;
  el('hint').textContent = 'Uploading to TikTok. Please keep this tab open.';
};
refresh();
