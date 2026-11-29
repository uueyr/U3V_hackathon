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
  $('#summary').textContent = '';
  $('#thin-note').hidden = true;
  $('#plan').hidden = true;
  $('#views').hidden = true;
  $('#view-note').hidden = true;
  pictures = {};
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
  const { red, yellow, green } = plan.counts;
  $('#summary').textContent = `${red} to cut · ${yellow} to check · ${green} to keep`;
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
  if (branch.can_mark) card.append(markButton(branch));
  card.append(askForm(branch.number));
  item.append(card);
  return item;
}

function markButton(branch) {
  const button = element('button', branch.marked ? 'Back to yellow' : 'Mark as red (cut)', 'button button-secondary');
  button.type = 'button';
  button.addEventListener('click', async () => {
    const mine = request;
    button.disabled = true;
    try {
      const plan = await post('/api/mark', {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ run_id: runId, branch: branch.number, red: !branch.marked }),
      });
      if (mine !== request) return;
      const open = [...document.querySelectorAll('#branches details[open]')].map((card) => card.dataset.number);
      showPlan(plan); // new picture, counts and cards
      for (const card of document.querySelectorAll('#branches > li > details')) card.open = open.includes(card.dataset.number);
      say(branch.marked ? `Branch ${branch.number} is yellow again.` : `Branch ${branch.number} is now marked to cut.`);
    } catch (error) {
      button.disabled = false;
      say(error.message, true);
    }
  });
  return button;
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
