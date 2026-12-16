(() => {
  const dialog = document.getElementById('media-picker-dialog');
  if (!dialog) return;

  const apiUrl = dialog.dataset.apiUrl;
  const search = document.getElementById('media-picker-search');
  const status = document.getElementById('media-picker-status');
  const results = document.getElementById('media-picker-results');
  let activeButton = null;
  let pendingRequest = null;
  let searchTimer = null;

  function showStatus(message) {
    status.textContent = message;
  }

  function chooseAsset(asset) {
    if (!activeButton) return;

    if (activeButton.dataset.targetField) {
      const wrapper = activeButton.closest('.form-field');
      const fieldName = activeButton.dataset.targetField;
      const hidden = wrapper.querySelector(`[name="media_asset_${fieldName}"]`);
      const preview = wrapper.querySelector('[data-selected-media-preview]');
      const fileInput = wrapper.querySelector('input[type="file"]');
      if (!hidden || !preview) {
        showStatus('This image field could not be updated. Refresh the form and try again.');
        return;
      }
      hidden.value = asset.id;
      preview.src = asset.url;
      preview.hidden = false;
      preview.alt = asset.alt_text || asset.name;
      const displayFrame = wrapper.querySelector('[data-image-preview]');
      if (displayFrame) {
        let displayImage = displayFrame.querySelector('[data-cms-image-preview]');
        if (!displayImage) {
          displayImage = document.createElement('img');
          displayImage.dataset.cmsImagePreview = '';
          displayImage.draggable = true;
          displayFrame.append(displayImage);
        }
        displayImage.src = asset.url;
        displayImage.alt = asset.alt_text || asset.name;
        document.dispatchEvent(new Event('image-display-preview'));
      }
      const label = wrapper.querySelector('[data-selected-media-name]');
      if (label) label.textContent = `Selected: ${asset.name}`;
      if (fileInput) fileInput.value = '';
      document.dispatchEvent(new CustomEvent('branding-media-selected', {
        detail: {fieldName, url: asset.url, alt: asset.alt_text || asset.name},
      }));
    } else if (activeButton.dataset.targetSelector) {
      const target = document.querySelector(activeButton.dataset.targetSelector);
      if (!target) {
        showStatus('The selected editor field is no longer available.');
        return;
      }
      if (activeButton.dataset.targetItemImage !== undefined) {
        const rowInput = document.getElementById('section-item-image-row');
        const rowNumber = Number.parseInt(rowInput?.value || '', 10);
        const lines = target.value.split('\n');
        if (!Number.isInteger(rowNumber) || rowNumber < 1 || rowNumber > lines.length) {
          showStatus('Enter a valid component item row number before selecting its image.');
          return;
        }
        const fields = lines[rowNumber - 1].split('|').map((field) => field.trim());
        while (fields.length < 3) fields.push('');
        fields[2] = asset.url;
        lines[rowNumber - 1] = fields.join(' | ');
        target.value = lines.join('\n');
      } else {
        target.value = asset.url;
      }
      target.dispatchEvent(new Event('input', { bubbles: true }));
      const altTarget = activeButton.dataset.altSelector
        ? document.querySelector(activeButton.dataset.altSelector)
        : null;
      if (altTarget && !altTarget.value) {
        altTarget.value = asset.alt_text || asset.name;
        altTarget.dispatchEvent(new Event('input', { bubbles: true }));
      }
    } else {
      showStatus('No destination image field was selected.');
      return;
    }

    dialog.close();
  }

  function renderAssets(assets) {
    results.replaceChildren();
    if (!assets.length) {
      showStatus('No matching images found.');
      return;
    }
    showStatus(`${assets.length} image${assets.length === 1 ? '' : 's'} available.`);
    assets.forEach((asset) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'media-picker-item';
      button.addEventListener('click', () => chooseAsset(asset));

      const image = document.createElement('img');
      image.src = asset.url;
      image.alt = asset.alt_text || asset.name;
      image.loading = 'lazy';

      const name = document.createElement('strong');
      name.textContent = asset.name;
      const details = document.createElement('span');
      details.textContent = `${asset.file_type || 'Image'} · ${Math.ceil(asset.size / 1024)} KB`;

      button.append(image, name, details);
      results.append(button);
    });
  }

  async function loadAssets() {
    if (pendingRequest) pendingRequest.abort();
    pendingRequest = new AbortController();
    showStatus('Loading images…');
    results.replaceChildren();
    const url = new URL(apiUrl, window.location.href);
    if (search.value.trim()) url.searchParams.set('q', search.value.trim());
    try {
      const response = await fetch(url, {
        credentials: 'same-origin',
        headers: { Accept: 'application/json' },
        signal: pendingRequest.signal,
      });
      if (!response.ok) throw new Error(`Image library request failed (${response.status}).`);
      const data = await response.json();
      if (!Array.isArray(data.results)) throw new Error('Image library returned an invalid response.');
      renderAssets(data.results);
    } catch (error) {
      if (error.name === 'AbortError') return;
      showStatus(error.message || 'Unable to load images from the Media Library.');
    }
  }

  document.querySelectorAll('[data-media-picker-open]').forEach((button) => {
    button.addEventListener('click', () => {
      activeButton = button;
      search.value = '';
      dialog.showModal();
      loadAssets();
      search.focus();
    });
  });
  document.querySelectorAll('input[type="file"]').forEach((fileInput) => {
    fileInput.addEventListener('change', () => {
      const wrapper = fileInput.closest('.form-field');
      const hidden = wrapper?.querySelector('[name^="media_asset_"]');
      if (hidden) hidden.value = '';
      const label = wrapper?.querySelector('[data-selected-media-name]');
      if (label) label.textContent = '';
    });
  });
  document.querySelector('[data-media-picker-close]')?.addEventListener('click', () => dialog.close());
  search.addEventListener('input', () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(loadAssets, 200);
  });
})();
