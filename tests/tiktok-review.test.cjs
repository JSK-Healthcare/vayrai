const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { File } = require('node:buffer');
const code = fs.readFileSync(path.join(__dirname, '../app/static/tiktok-review.js'), 'utf8');
const bytes = Buffer.from('000000106674797069736f6d00000000', 'hex');
const mp4 = 'data:video/mp4;base64,' + bytes.toString('base64');

function fixture() {
  class Transfer {
    files = [];
    items = { add: f => this.files.push(f) };
  }
  const elements = { video: { files: [], set value(v){if (!v) this.files = []}, dispatchEvent(){ this.onchange(); } },
    privacy: { value: '', querySelector: () => ({}) },
    consent: {}, brand: {}, commercial: {}, partner: {} };
  const nodes = {review:{elements}, preview:{load(){},removeAttribute(){},videoWidth:720,duration:8,dataset:{limit:'60'}},
    send:{}, 'paste-video':{}, 'paste-tools':{}, 'paste-message':{}, label:{}, brands:{}, paid:{}, hint:{}};
  vm.runInNewContext(code, {document:{getElementById:id=>nodes[id]}, File, DataTransfer:Transfer,
    Event, atob, URL:{createObjectURL:()=> 'blob:local', revokeObjectURL(){}}});
  const box = nodes['paste-video'];
  return {elements,nodes,box,load(value){box.value=value;box.oninput();}};
}
test('Local MP4 preview preserves bytes and requires a new explicit approval', async () => {
  const {nodes,elements,box,load} = fixture();
  load(mp4);
  assert.equal(box.value, '');
  assert.equal(nodes.send.disabled, true);
  const file = elements.video.files[0];
  assert.equal(file.type,'video/mp4');
  assert.deepEqual(Buffer.from(await file.arrayBuffer()),bytes);
  nodes.preview.onloadeddata();
  assert.equal(nodes.send.disabled, true);
  elements.privacy.value='SELF_ONLY';
  nodes.review.oninput({target:elements.privacy});
  assert.equal(nodes.send.disabled, true);
  elements.consent.checked = true;
  nodes.review.oninput({target:elements.consent});
  assert.equal(nodes.send.disabled, false);
  box.onpaste({preventDefault(){},clipboardData:{files:[file]}});
  assert.equal(elements.consent.checked,false);
  assert.equal(nodes.send.disabled,true);
});
test('Remote links, wrong MIME, invalid data, oversized files and multiple items cannot post', () => {
  const {nodes,elements,box,load} = fixture();
  for (const value of ['https://invalid.example/a.mp4','data:text/html;base64,QQ==',
      'data:video/mp4;base64,!!!','data:video/mp4;base64,QQ==',mp4+'A'.repeat(1400000)]) {
    elements.consent.checked=true;
    load(value);
    assert.equal(elements.consent.checked,false);
    assert.equal(box.value,'');
    assert.equal(nodes.send.disabled,true);
    assert.ok(nodes['paste-message'].textContent);
  }
  const f = new File([bytes], 'file.mp4', {type:'video/mp4'});
  box.onpaste({preventDefault(){},clipboardData:{files:[f,f]}});
  assert.equal(nodes.send.disabled,true);
  assert.ok(nodes['paste-message'].textContent);
});
