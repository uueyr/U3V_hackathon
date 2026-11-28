const photo = document.querySelector('#photo');
const dropZone = document.querySelector('#drop-zone');
const prompt = document.querySelector('#upload-prompt');
const preview = document.querySelector('#preview');
const previewImage = document.querySelector('#preview-image');
const filename = document.querySelector('#filename');
const choose = document.querySelector('#choose');
const remove = document.querySelector('#remove');
const status = document.querySelector('#status');

let previewUrl;
let selection = 0;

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
  filename.textContent = file.name;
  prompt.hidden = true;
  preview.hidden = false;
  remove.hidden = false;
  choose.textContent = 'Replace photo';
  status.textContent = 'Photo preview ready.';
}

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
