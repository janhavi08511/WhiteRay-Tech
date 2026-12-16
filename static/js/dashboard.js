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

document.querySelectorAll('.cms-form[data-image-preview-profile="team"] [data-file-preview]').forEach((preview) => {
  const input = document.getElementById(`id_${preview.dataset.filePreview}`);
  input?.addEventListener('change', () => {
    const file = input.files?.[0];
    if (!file || !file.type.startsWith('image/')) return;

    let frame = preview.querySelector('[data-image-preview]');
    if (!frame) {
      frame = document.createElement('div');
      frame.className = 'cms-image-preview';
      frame.dataset.imagePreview = '';
      frame.dataset.displayProfile = document.querySelector('.cms-form')?.dataset.imagePreviewProfile || 'custom';
      preview.prepend(frame);
    }
    let image = frame.querySelector('img');
    if (!image) {
      image = document.createElement('img');
      image.alt = `Preview of ${preview.dataset.filePreview.replaceAll('_', ' ')}`;
      image.dataset.cmsImagePreview = '';
      image.draggable = true;
      frame.append(image);
    }
    if (image.dataset.objectUrl) URL.revokeObjectURL(image.dataset.objectUrl);
    image.dataset.objectUrl = URL.createObjectURL(file);
    image.src = image.dataset.objectUrl;
    updateImagePreviews();
  });
});

const imagePresetDefaults = {
  team: {fit: 'cover', ratio: '1-1', width: 180, height: 180, horizontal: 'center', vertical: 'top', x: 50, y: 20}
};

function updateImagePreviews() {
  const fieldValue = (name, fallback = '') => document.getElementById(`id_${name}`)?.value || fallback;
  const selectedPreset = fieldValue('image_preset');
  const profile = selectedPreset && selectedPreset !== 'custom'
    ? selectedPreset
    : (document.querySelector('[data-image-preview]')?.dataset.displayProfile || 'custom');
  const defaults = imagePresetDefaults[profile] || {};
  const fit = fieldValue('image_fit', defaults.fit || 'cover');
  const ratio = fieldValue('image_aspect_ratio', defaults.ratio || 'original');
  const horizontal = fieldValue('image_horizontal_alignment', defaults.horizontal || 'center');
  const vertical = fieldValue('image_vertical_alignment', defaults.vertical || 'center');
  const positions = {left: 0, center: 50, right: 100, top: 0, bottom: 100};
  const x = fieldValue('image_position_x', defaults.x ?? positions[horizontal] ?? 50);
  const y = fieldValue('image_position_y', defaults.y ?? positions[vertical] ?? 50);
  const widths = {team: 180};
  const ratios = {'1-1': [1, 1], '4-3': [4, 3], '16-9': [16, 9]};
  document.querySelectorAll('[data-image-preview]').forEach((frame) => {
    const activeProfile = frame.dataset.displayProfile || profile;
    const activeDefaults = imagePresetDefaults[activeProfile] || defaults;
    const width = Number(fieldValue('image_width', activeDefaults.width || widths[activeProfile] || 280));
    const heightSetting = fieldValue('image_height', activeDefaults.height || '');
    const dimensions = heightSetting ? [width, Number(heightSetting)] : (ratios[ratio] || ratios[activeDefaults.ratio] || [16, 9]);
    frame.style.width = `min(100%, ${width}px)`;
    frame.style.aspectRatio = `${dimensions[0]} / ${dimensions[1]}`;
    frame.style.backgroundColor = fieldValue('image_background_color');
    frame.style.borderRadius = `${Number(fieldValue('image_border_radius', 0)) || 0}px`;
    const image = frame.querySelector('[data-cms-image-preview]');
    if (!image) return;
    image.style.objectFit = fit === 'original' ? 'contain' : fit;
    image.style.objectPosition = `${x}% ${y}%`;
  });
}

document.addEventListener('image-display-preview', updateImagePreviews);

document.querySelector('#id_image_preset')?.addEventListener('change', (event) => {
  const preset = imagePresetDefaults[event.target.value];
  if (preset) {
    const fields = {
      image_fit: preset.fit,
      image_aspect_ratio: preset.ratio,
      image_horizontal_alignment: preset.horizontal,
      image_vertical_alignment: preset.vertical,
      image_position_x: preset.x,
      image_position_y: preset.y,
      image_width: preset.width,
      image_height: preset.height
    };
    Object.entries(fields).forEach(([name, value]) => {
      const field = document.getElementById(`id_${name}`);
      if (field) field.value = value;
    });
  }
  updateImagePreviews();
});

[
  'image_fit', 'image_aspect_ratio', 'image_horizontal_alignment', 'image_vertical_alignment',
  'image_position_x', 'image_position_y', 'image_width', 'image_height',
  'image_border_radius', 'image_background_color'
].forEach((name) => {
  document.getElementById(`id_${name}`)?.addEventListener('input', updateImagePreviews);
  document.getElementById(`id_${name}`)?.addEventListener('change', updateImagePreviews);
});

document.getElementById('id_image_horizontal_alignment')?.addEventListener('change', (event) => {
  const position = document.getElementById('id_image_position_x');
  if (position) position.value = String({left: 0, center: 50, right: 100}[event.target.value] ?? 50);
  updateImagePreviews();
});
document.getElementById('id_image_vertical_alignment')?.addEventListener('change', (event) => {
  const position = document.getElementById('id_image_position_y');
  if (position) position.value = String({top: 0, center: 50, bottom: 100}[event.target.value] ?? 50);
  updateImagePreviews();
});

document.querySelectorAll('[data-image-preview]').forEach((frame) => {
  frame.addEventListener('pointerdown', (event) => {
    const image = event.target.closest('[data-cms-image-preview]');
    if (!image) return;
    image.setPointerCapture(event.pointerId);
    image.dataset.dragX = String(event.clientX);
    image.dataset.dragY = String(event.clientY);
  });
  frame.addEventListener('pointermove', (event) => {
    const image = event.target.closest('[data-cms-image-preview]');
    if (!image || !image.hasPointerCapture(event.pointerId)) return;
    const bounds = frame.getBoundingClientRect();
    const xField = document.getElementById('id_image_position_x');
    const yField = document.getElementById('id_image_position_y');
    const currentX = Number(xField?.value || 50);
    const currentY = Number(yField?.value || 50);
    const nextX = Math.max(0, Math.min(100, currentX - ((event.clientX - Number(image.dataset.dragX)) / bounds.width) * 100));
    const nextY = Math.max(0, Math.min(100, currentY - ((event.clientY - Number(image.dataset.dragY)) / bounds.height) * 100));
    if (xField) xField.value = String(Math.round(nextX));
    if (yField) yField.value = String(Math.round(nextY));
    image.dataset.dragX = String(event.clientX);
    image.dataset.dragY = String(event.clientY);
    updateImagePreviews();
  });
});

updateImagePreviews();
