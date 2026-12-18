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
  fields.consent.checked = false;
  el('paste-message').textContent = '';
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
// Only handle a paste in the dedicated field. No clipboard reads, remote
// fetches or form fields containing encoded media are required.
const pasteBox = el('paste-video'), pasteTools = el('paste-tools');
const pasteLimit = 1024 * 1024, prefix = 'data:video/mp4;base64,';
function importVideo(file, value) {
  pasteBox.value = '';
  if (sending) return;
  try {
    if (!file) {
      if (!value.startsWith(prefix) || value.length > prefix.length + 4 * Math.ceil(pasteLimit / 3)) throw Error();
      const bytes = Uint8Array.from(atob(value.slice(prefix.length)), c => c.charCodeAt(0));
      if (bytes.length < 16 || String.fromCharCode(...bytes.subarray(4,8)) !== 'ftyp') throw Error();
      file = new File([bytes], 'pasted-video.mp4', {type:'video/mp4'});
    }
    if (file.type !== 'video/mp4' || !file.size || file.size > pasteLimit) throw Error();
    const list = new DataTransfer();
    list.items.add(file);
    fields.video.files = list.files;
    fields.video.dispatchEvent(new Event('change', {bubbles:true}));
    pasteTools.open = false;
  } catch {
    fields.video.value = '';
    fields.video.dispatchEvent(new Event('change', {bubbles:true}));
    el('paste-message').textContent = 'Paste one MP4 up to 1 MiB or use Choose File.';
    refresh();
  }
}
if (pasteBox && typeof DataTransfer === 'function') {
  pasteTools.hidden = false;
  pasteBox.onpaste = event => {
    event.preventDefault();
    const data = event.clipboardData;
    const files = data?.files;
    if (files?.length) importVideo(files.length === 1 ? files[0] : null, '');
    else importVideo(null, data?.getData('text/plain') || '');
  };
  pasteBox.oninput = () => importVideo(null, pasteBox.value);
}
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
