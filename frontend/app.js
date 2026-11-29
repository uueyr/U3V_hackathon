const photo = document.querySelector('#photo');
const dropZone = document.querySelector('#drop-zone');
const prompt = document.querySelector('#upload-prompt');
const preview = document.querySelector('#preview');
const previewImage = document.querySelector('#preview-image');
const previewLines = document.querySelector('#preview-lines');
const toggleLines = document.querySelector('#toggle-lines');
const filename = document.querySelector('#filename');
const choose = document.querySelector('#choose');
const remove = document.querySelector('#remove');
const status = document.querySelector('#status');

let previewUrl;
let selection = 0;

function drawOutlines(image) {
  const scale = Math.min(1, 900 / Math.max(image.naturalWidth, image.naturalHeight));
  const width = Math.max(1, Math.round(image.naturalWidth * scale));
  const height = Math.max(1, Math.round(image.naturalHeight * scale));
  previewLines.width = width;
  previewLines.height = height;

  const context = previewLines.getContext('2d');
  context.drawImage(image, 0, 0, width, height);
  const frame = context.getImageData(0, 0, width, height);
  const pixels = frame.data;
  const lightness = new Float32Array(width * height);

  for (let index = 0; index < lightness.length; index++) {
    const offset = index * 4;
    lightness[index] = 0.2126 * pixels[offset] + 0.7152 * pixels[offset + 1]
      + 0.0722 * pixels[offset + 2];
  }

  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      const index = y * width + x;
      const horizontal = lightness[index + 1] - lightness[index - 1];
      const vertical = lightness[index + width] - lightness[index - width];
      if (horizontal ** 2 + vertical ** 2 < 45 ** 2) continue;

      const offset = index * 4;
      pixels[offset] = 70;
      pixels[offset + 1] = 220;
      pixels[offset + 2] = 255;
    }
  }

  context.putImageData(frame, 0, 0);
}

function setLinesVisible(visible) {
  previewImage.hidden = visible;
  previewLines.hidden = !visible;
  toggleLines.textContent = visible ? 'Show original' : 'Show edges (not AI)';
}

async function showPhoto(file) {
  const request = ++selection;
  delete status.dataset.error;
  status.textContent = '';
  if (!file) return;
  if (file.type && !file.type.startsWith('image/')) {
    status.dataset.error = '';
    status.textContent = 'Choose an image file, such as a JPEG or PNG.';
    return;
  }

  const url = URL.createObjectURL(file);
  const image = new Image();
  image.src = url;

  try {
    await image.decode();
  } catch {
    URL.revokeObjectURL(url);
    if (request === selection) {
      status.dataset.error = '';
      status.textContent = 'This photo could not be opened. Try a JPEG or PNG.';
    }
    return;
  }

  if (request !== selection) {
    URL.revokeObjectURL(url);
    return;
  }

  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = url;
  previewImage.src = url;
  drawOutlines(image);
  setLinesVisible(false);
  toggleLines.disabled = false;
  filename.textContent = file.name;
  prompt.hidden = true;
  preview.hidden = false;
  remove.hidden = false;
  choose.textContent = 'Replace photo';
  status.textContent = 'Photo preview ready.';
}

toggleLines.addEventListener('click', () => setLinesVisible(previewLines.hidden));

choose.addEventListener('click', () => photo.click());
photo.addEventListener('change', () => {
  showPhoto(photo.files[0]);
  photo.value = '';
});

remove.addEventListener('click', () => {
  selection += 1;
  URL.revokeObjectURL(previewUrl);
  previewUrl = undefined;
  previewImage.removeAttribute('src');
  previewLines.width = 0;
  setLinesVisible(false);
  toggleLines.disabled = true;
  filename.textContent = '';
  delete status.dataset.error;
  status.textContent = 'Photo removed.';
  preview.hidden = true;
  prompt.hidden = false;
  remove.hidden = true;
  choose.textContent = 'Choose photo';
  choose.focus();
});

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
