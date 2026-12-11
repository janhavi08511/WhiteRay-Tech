document.querySelector('.sidebar-toggle')?.addEventListener('click', () => {
  document.querySelector('.sidebar')?.classList.toggle('open');
});

const dialog = document.querySelector('#confirm-dialog');
const form = document.querySelector('#confirm-form');
document.querySelectorAll('[data-delete-url]').forEach((button) => {
  button.addEventListener('click', () => {
    if (form) form.action = button.dataset.deleteUrl;
    dialog?.showModal();
  });
});
document.querySelectorAll('form[data-confirm]').forEach((confirmForm) => {
  confirmForm.addEventListener('submit', (event) => {
    if (!window.confirm(confirmForm.dataset.confirm)) event.preventDefault();
  });
});
document.querySelector('#cancel-delete')?.addEventListener('click', () => dialog?.close());

document.querySelectorAll('select[data-icon-picker]').forEach((select) => {
  const control = document.createElement('span');
  control.className = 'icon-picker-control';
  const preview = document.createElement('span');
  preview.className = 'icon-picker-preview';
  preview.setAttribute('aria-hidden', 'true');
  select.before(control);
  control.append(preview, select);

  const updatePreview = () => {
    const option = select.selectedOptions[0];
    preview.textContent = option?.textContent?.split(' ')[0] || select.value;
    preview.setAttribute('title', option?.textContent || 'Selected icon');
  };
  select.addEventListener('change', updatePreview);
  updatePreview();
});

document.querySelectorAll('[data-file-preview]').forEach((preview) => {
  const input = document.getElementById(`id_${preview.dataset.filePreview}`);
  input?.addEventListener('change', () => {
    const file = input.files?.[0];
    if (!file || !file.type.startsWith('image/')) return;

    let image = preview.querySelector('img');
    if (!image) {
      image = document.createElement('img');
      image.alt = `Preview of ${preview.dataset.filePreview.replaceAll('_', ' ')}`;
      preview.prepend(image);
    }
    if (image.dataset.objectUrl) URL.revokeObjectURL(image.dataset.objectUrl);
    image.dataset.objectUrl = URL.createObjectURL(file);
    image.src = image.dataset.objectUrl;
  });
});
