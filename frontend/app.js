const $ = (selector) => document.querySelector(selector);

const photo = $('#photo');
const tree = $('#tree-type');
const dropZone = $('#drop-zone');
const uploadPrompt = $('#upload-prompt');
const preview = $('#preview');
const previewImage = $('#preview-image');
const filename = $('#filename');
const choose = $('#choose');
const analyse = $('#analyse');
const remove = $('#remove');
const status = $('#status');

let chosenFile;
let previewUrl;
let runId;
let pictures = {}; // plan, mask and plain photo of the current result
let heightLimit = null; // height line: share of the picture from the top, or null
const done = new Set(); // numbers of the branches ticked off as cut
let request = 0; // answers to an older photo are ignored

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text; // text only: nothing from the server is read as HTML
  if (className) node.className = className;
  return node;
}

function say(message, isError = false) {
  status.textContent = message;
  if (isError) status.dataset.error = '';
  else delete status.dataset.error;
}

function setStep(id) {
  for (const step of ['step-upload', 'step-review']) {
    if (step === id) $(`#${step}`).setAttribute('aria-current', 'step');
    else $(`#${step}`).removeAttribute('aria-current');
  }
}

function updateButtons() {
  analyse.disabled = !(chosenFile && tree.value);
}

function clearPlan() {
  request += 1;
  runId = undefined;
  analyse.textContent = 'Make my plan';
  $('#messages').replaceChildren();
  $('#branches').replaceChildren();
  done.clear();
  $('#checklist-hint').hidden = true;
  $('#thin-note').hidden = true;
  $('#plan').hidden = true;
  $('#views').hidden = true;
  $('#view-note').hidden = true;
  pictures = {};
  heightLimit = null;
  showHeightLine();
  $('#height-toggle').hidden = true;
  $('#export').hidden = true;
  $('#always').hidden = true;
  $('#empty').hidden = false;
  setStep('step-upload');
}

function showPhoto(file) {
  if (!file) return;
  const isHeic = /\.(heic|heif)$/i.test(file.name);
  if (file.type && !file.type.startsWith('image/') && !isHeic) {
    say('Choose an image file, such as a JPEG or an iPhone photo.', true);
    return;
  }
  clearPlan();
  chosenFile = file;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(file);
  // some browsers can't show HEIC; the app can still analyse it
  previewImage.hidden = false;
  previewImage.onerror = () => { previewImage.hidden = true; };
  previewImage.src = previewUrl;
  filename.textContent = file.name;
  uploadPrompt.hidden = true;
  preview.hidden = false;
  remove.hidden = false;
  choose.textContent = 'Replace photo';
  updateButtons();
  say(tree.value ? 'Photo ready.' : 'Photo ready. Now choose the tree type.');
}

function removePhoto() {
  clearPlan();
  chosenFile = undefined;
  URL.revokeObjectURL(previewUrl);
  previewUrl = undefined;
  previewImage.onerror = null;
  previewImage.removeAttribute('src');
  filename.textContent = '';
  preview.hidden = true;
  uploadPrompt.hidden = false;
  remove.hidden = true;
  choose.textContent = 'Choose photo';
  updateButtons();
  say('Photo removed.');
  choose.focus();
}

async function post(url, options) {
  const response = await fetch(url, { method: 'POST', ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong.');
  return data;
}

async function makePlan() {
  clearPlan();
  const mine = request;
  const body = new FormData();
  body.append('photo', chosenFile);
  body.append('tree', tree.value);
  analyse.disabled = true;
  analyse.textContent = 'Looking at your tree…';
  say('Finding your tree and its branches. This can take up to a minute.');
  try {
    const plan = await post('/api/analyse', { body });
    if (mine !== request) return;
    showPlan(plan);
    say(plan.image ? 'Your plan is ready.' : 'We could not make a plan from this photo.', !plan.image);
  } catch (error) {
    if (mine === request) say(error.message === 'Failed to fetch' ? 'The app is not running.' : error.message, true);
  } finally {
    if (mine === request) {
      analyse.textContent = 'Make my plan';
      updateButtons();
    }
  }
}

function showPlan(plan) {
  runId = plan.run_id;
  $('#empty').hidden = true;
  $('#messages').replaceChildren(...plan.messages.map((message) => element('p', message, 'banner')));
  pictures = { image: plan.image, mask_image: plan.mask_image, photo_image: plan.photo_image };
  const available = Object.keys(pictures).filter((name) => pictures[name]);
  if (available.length) {
    for (const button of document.querySelectorAll('[data-view]')) button.hidden = !pictures[button.dataset.view];
    $('#views').hidden = false;
    $('#plan').hidden = false;
    showPicture(available[0]);
  }
  if (!plan.image) return;
  $('#height-toggle').hidden = false;
  $('#export').hidden = false;
  for (const number of done) {
    if (!plan.branches.some((b) => b.number === number && b.colour === 'red')) done.delete(number);
  }
  $('#checklist-hint').hidden = !plan.branches.some((b) => b.colour === 'red');
  $('#branches').replaceChildren(...plan.branches.map(branchCard));
  $('#dead-wood').textContent = plan.dead_wood_tip;
  $('#thin-note').textContent = plan.thin_note || '';
  $('#thin-note').hidden = !plan.thin_note;
  $('#always').hidden = false;
  setStep('step-review');
}

function showPicture(name) {
  $('#plan-image').src = pictures[name];
  $('#plan-link').href = pictures[name];
  $('#view-note').hidden = name !== 'mask_image';
  for (const button of document.querySelectorAll('[data-view]')) {
    button.setAttribute('aria-pressed', String(button.dataset.view === name));
  }
}

function line(label, text) {
  const paragraph = element('p');
  paragraph.append(element('strong', `${label} `), text);
  return paragraph;
}

function branchCard(branch) {
  const item = element('li');
  const card = element('details', '', branch.colour);
  card.dataset.number = branch.number;
  card.append(element('summary', `Branch ${branch.number}: ${branch.label}`));
  card.append(element('p', branch.why));
  if (branch.check) {
    card.append(line('Check at the tree:', branch.check), line('Yes:', branch.if_yes), line('No:', branch.if_no));
  }
  if (branch.how) card.append(line('How to cut:', branch.how));
  card.append(element('p', `${branch.rule}. Source: ${branch.sources.join('; ')}`, 'sources'));
  card.append(markButtons(branch));
  card.append(askForm(branch.number));
  if (branch.colour === 'red') item.append(checkbox(branch.number, card));
  item.append(card);
  return item;
}

// ask the server to change the plan, then show it with the same cards open
async function change(url, body, done) {
  const mine = request;
  try {
    const plan = await post(url, {
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: runId, ...body }),
    });
    if (mine !== request) return;
    const open = [...document.querySelectorAll('#branches details[open]')].map((card) => card.dataset.number);
    showPlan(plan);
    for (const card of document.querySelectorAll('#branches > li > details')) card.open = open.includes(card.dataset.number);
    say(done);
  } catch (error) {
    say(error.message, true);
  }
}

function markButtons(branch) {
  const row = element('div', '', 'marks');
  const add = (text, choice, done) => {
    const button = element('button', text, 'button button-secondary');
    button.type = 'button';
    button.addEventListener('click', () => {
      button.disabled = true;
      change('/api/mark', { branch: branch.number, choice }, done);
    });
    row.append(button);
  };
  if (branch.choice) {
    add('Undo my choice', null, `Branch ${branch.number} is as the plan had it.`);
  } else {
    if (branch.colour !== 'red') add('Mark as red (cut)', 'cut', `Branch ${branch.number} is now marked to cut.`);
    add('Mark as green (keep)', 'keep', `Branch ${branch.number} is now marked to keep.`);
  }
  return row;
}

// ── PDF ──────────────────────────────────────────────────
$('#export').addEventListener('click', async () => {
  const button = $('#export');
  button.disabled = true;
  say('Making your PDF…');
  try {
    const response = await fetch('/api/pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: runId, done: [...done] }),
    });
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'The PDF could not be made.');
    const url = URL.createObjectURL(await response.blob());
    const link = element('a');
    link.href = url;
    link.download = 'pruning-plan.pdf';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    say('Your PDF is in your downloads.');
  } catch (error) {
    say(error.message, true);
  } finally {
    button.disabled = false;
  }
});

// ── height line ──────────────────────────────────────────
function showHeightLine() {
  const line = $('#height-line');
  line.hidden = heightLimit === null;
  $('#height-toggle').textContent = heightLimit === null ? 'Set a height limit' : 'Remove height limit';
  if (heightLimit === null) return;
  line.style.top = `${heightLimit * 100}%`;
  line.setAttribute('aria-valuenow', Math.round((1 - heightLimit) * 100));
}

function sendHeight() {
  change('/api/height', { limit: heightLimit },
    heightLimit === null ? 'Height limit removed.' : 'Branches above your line are marked yellow.');
}

function moveLine(share) {
  heightLimit = Math.min(0.95, Math.max(0.02, share));
  showHeightLine();
}

$('#height-toggle').addEventListener('click', () => {
  heightLimit = heightLimit === null ? 0.25 : null;
  showHeightLine();
  sendHeight();
});

const heightLine = $('#height-line');
heightLine.addEventListener('pointerdown', (event) => {
  event.preventDefault();
  heightLine.setPointerCapture(event.pointerId);
});
heightLine.addEventListener('pointermove', (event) => {
  if (!heightLine.hasPointerCapture(event.pointerId)) return;
  const box = $('#picture').getBoundingClientRect();
  moveLine((event.clientY - box.top) / box.height);
});
heightLine.addEventListener('pointerup', sendHeight);
heightLine.addEventListener('keydown', (event) => {
  if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
  event.preventDefault();
  moveLine(heightLimit + (event.key === 'ArrowUp' ? -0.02 : 0.02));
});
heightLine.addEventListener('keyup', (event) => {
  if (event.key === 'ArrowUp' || event.key === 'ArrowDown') sendHeight();
});

// the checklist: one box beside every branch that is to be cut
function checkbox(number, card) {
  const label = element('label', '', 'done');
  const box = element('input');
  box.type = 'checkbox';
  box.checked = done.has(number);
  box.setAttribute('aria-label', `Branch ${number} is cut`);
  card.classList.toggle('is-done', box.checked);
  box.addEventListener('change', () => {
    if (box.checked) done.add(number);
    else done.delete(number);
    card.classList.toggle('is-done', box.checked);
  });
  label.append(box, 'Done');
  return label;
}

function askForm(number) {
  const wrapper = element('div');
  const form = element('form', '', 'ask');
  const input = element('input');
  input.type = 'text';
  input.maxLength = 300;
  input.required = true;
  input.placeholder = 'Ask about this branch';
  input.setAttribute('aria-label', `Ask about branch ${number}`);
  const button = element('button', 'Ask', 'button button-secondary');
  button.type = 'submit';
  const answer = element('div', '', 'answer');
  answer.setAttribute('role', 'status');
  form.append(input, button);
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    button.disabled = true;
    answer.replaceChildren(element('p', 'Looking in the guides…'));
    try {
      const reply = await post('/api/ask', {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ run_id: runId, branch: number, question: input.value }),
      });
      showAnswer(answer, reply);
    } catch (error) {
      answer.replaceChildren(element('p', error.message));
    } finally {
      button.disabled = false;
    }
  });
  wrapper.append(form, answer);
  return wrapper;
}

function showAnswer(target, reply) {
  const passages = element('details');
  passages.append(element('summary', 'Guide passages used'));
  passages.append(...reply.passages.map((p) => element('p', `${p.text} (${p.source})`, 'sources')));
  target.replaceChildren(
    element('p', `${reply.decision} · ${reply.rule}`, 'sources'),
    element('p', reply.text),
    element('p', reply.label, 'sources'),
    passages,
  );
}

// ── example photos ───────────────────────────────────────
function showExamples(open) {
  $('#examples').hidden = !open;
  $('#examples-toggle').setAttribute('aria-expanded', String(open));
}

// load the example like an uploaded photo, then make its plan
async function useExample(example) {
  showExamples(false);
  say('Loading the example…');
  try {
    const response = await fetch(`/api/examples/${encodeURIComponent(example.name)}`);
    if (!response.ok) throw new Error();
    const blob = await response.blob();
    tree.value = example.tree;
    showPhoto(new File([blob], example.name, { type: blob.type }));
    await makePlan();
  } catch {
    say('This example could not be loaded.', true);
  }
}

function exampleButton(example, index) {
  const button = element('button', '', 'example');
  button.type = 'button';
  const image = element('img');
  image.src = `/api/examples/${encodeURIComponent(example.name)}?small=true`;
  image.alt = `Example photo ${index + 1}`;
  button.append(image, element('span', `Example ${index + 1}`));
  if (example.note) button.append(element('small', example.note));
  button.addEventListener('click', () => useExample(example));
  return button;
}

fetch('/api/examples')
  .then((response) => response.json())
  .then((list) => {
    $('#examples').replaceChildren(...list.map(exampleButton));
    $('#examples-toggle').hidden = !list.length;
  })
  .catch(() => {});
$('#examples-toggle').addEventListener('click', () => showExamples($('#examples').hidden));

fetch('/api/info')
  .then((response) => response.json())
  .then((info) => $('#tips').replaceChildren(...info.photo_tips.map((tip) => element('li', tip))))
  .catch(() => say('The app is not running. Start it with: python server.py', true));

for (const button of document.querySelectorAll('[data-view]')) {
  button.addEventListener('click', () => showPicture(button.dataset.view));
}
choose.addEventListener('click', () => photo.click());
photo.addEventListener('change', () => {
  showPhoto(photo.files[0]);
  photo.value = '';
});
tree.addEventListener('change', () => {
  clearPlan();
  updateButtons();
});
analyse.addEventListener('click', makePlan);
remove.addEventListener('click', removePhoto);

dropZone.addEventListener('dragover', (event) => {
  if (!event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = 'copy';
  dropZone.classList.add('is-dragging');
});
dropZone.addEventListener('dragleave', (event) => {
  if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove('is-dragging');
});
dropZone.addEventListener('drop', (event) => {
  event.preventDefault();
  dropZone.classList.remove('is-dragging');
  showPhoto(event.dataTransfer.files[0]);
});
