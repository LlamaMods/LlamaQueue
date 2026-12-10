(() => {
  const STORAGE_KEY = 'llamaqueue-tester-tools-enabled';
  const readEnabled = () => {
    try { return localStorage.getItem(STORAGE_KEY) === 'true'; }
    catch (_) { return false; }
  };
  const applyVisibility = enabled => {
    const queueForm = document.getElementById('tester-test-queue-form');
    const previewButton = document.getElementById('preview-chat');
    [queueForm, previewButton].forEach(element => {
      if (!element) return;
      element.hidden = !enabled;
      element.style.display = enabled ? '' : 'none';
    });
    const toggle = document.getElementById('tester-tools-toggle');
    if (toggle) toggle.checked = enabled;
    const status = document.getElementById('tester-tools-status');
    if (status) status.textContent = enabled ? 'Tester tools are visible.' : 'Tester tools are hidden.';
  };

  document.addEventListener('DOMContentLoaded', () => {
    applyVisibility(readEnabled());
    const toggle = document.getElementById('tester-tools-toggle');
    toggle?.addEventListener('change', () => {
      const enabled = toggle.checked;
      try { localStorage.setItem(STORAGE_KEY, enabled ? 'true' : 'false'); }
      catch (_) {
        toggle.checked = false;
        applyVisibility(false);
        return;
      }
      applyVisibility(enabled);
    });
  });

  window.addEventListener('storage', event => {
    if (event.key === STORAGE_KEY) applyVisibility(event.newValue === 'true');
  });
})();
