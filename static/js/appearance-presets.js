document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("appearance-form");
  const feedback = document.getElementById("appearance-preset-feedback");
  if (!form) return;
  const fields = ["background_color", "surface_color", "raised_surface_color", "accent_color", "accent_text_color", "text_color", "muted_text_color", "border_color", "font_family", "font_size", "corner_radius", "density"];
  const colorFields = fields.slice(0, 8);
  const currentValues = () => {
    const values = {};
    fields.forEach(key => {
      const field = form.elements.namedItem(key);
      if (field) values[key] = field.value;
    });
    return values;
  };
  const setStatus = (slot, text) => {
    const el = document.getElementById(`appearance-preset-status-${slot}`);
    if (el) el.textContent = text;
  };
  const renderSlot = item => {
    const slot = item.slot;
    const load = document.querySelector(`[data-appearance-load="${slot}"]`);
    const remove = document.querySelector(`[data-appearance-delete="${slot}"]`);
    const save = document.querySelector(`[data-appearance-save="${slot}"]`);
    const name = document.getElementById(`appearance-preset-name-${slot}`);
    const swatches = document.getElementById(`appearance-preset-swatches-${slot}`);
    const card = document.getElementById(`appearance-preset-card-${slot}`);
    if (load) load.disabled = !item.saved;
    if (remove) remove.hidden = !item.saved;
    if (card) card.classList.toggle("is-saved", !!item.saved);
    if (name && item.saved && item.name) name.value = item.name;
    if (save) save.textContent = item.saved ? "Overwrite saved look" : "Save current look";
    if (swatches) {
      swatches.replaceChildren();
      (item.colors || []).forEach(color => {
        if (!/^#[0-9a-f]{6}$/i.test(color)) return;
        const chip = document.createElement("span");
        chip.className = "appearance-preset-swatch";
        chip.style.backgroundColor = color;
        chip.title = color.toUpperCase();
        chip.setAttribute("aria-label", color.toUpperCase());
        swatches.append(chip);
      });
      swatches.hidden = !item.saved || !swatches.childElementCount;
    }
    if (item.saved && item.updated_at) {
      const date = new Date(item.updated_at);
      setStatus(slot, `Saved · ${Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString()}`);
    } else setStatus(slot, "Empty slot · ready for a new look");
  };
  async function request(url, options) {
    const response = await fetch(url, options);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "That appearance action could not be completed.");
    return data;
  }
  async function refresh() {
    try {
      const data = await request("/api/appearance-presets");
      (data.slots || []).forEach(renderSlot);
    } catch (error) { if (feedback) feedback.textContent = error.message; }
  }
  document.querySelectorAll("[data-appearance-save]").forEach(button => button.addEventListener("click", async () => {
    const slot = Number(button.dataset.appearanceSave);
    const nameField = document.getElementById(`appearance-preset-name-${slot}`);
    const name = nameField.value.trim() || `Appearance ${slot}`;
    if (button.textContent.includes("Overwrite") && !window.confirm(`Replace the saved look in slot ${slot} with your current appearance?`)) return;
    button.disabled = true;
    if (feedback) feedback.textContent = `Saving ${name}…`;
    try {
      const data = await request(`/api/appearance-presets/${slot}/save`, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({...currentValues(), name})
      });
      if (feedback) feedback.textContent = `${data.name} saved successfully.`;
      await refresh();
    } catch (error) { if (feedback) feedback.textContent = error.message; }
    finally { button.disabled = false; }
  }));
  document.querySelectorAll("[data-appearance-load]").forEach(button => button.addEventListener("click", async () => {
    const slot = Number(button.dataset.appearanceLoad);
    const name = document.getElementById(`appearance-preset-name-${slot}`).value || `Appearance ${slot}`;
    if (!window.confirm(`Load “${name}”? This replaces your current website appearance.`)) return;
    button.disabled = true;
    if (feedback) feedback.textContent = `Loading ${name}…`;
    try {
      await request(`/api/appearance-presets/${slot}/load`, {method: "POST"});
      window.location.href = "/settings?saved=appearance";
    } catch (error) {
      if (feedback) feedback.textContent = error.message;
      button.disabled = false;
    }
  }));
  document.querySelectorAll("[data-appearance-delete]").forEach(button => button.addEventListener("click", async () => {
    const slot = Number(button.dataset.appearanceDelete);
    const name = document.getElementById(`appearance-preset-name-${slot}`).value || `Appearance ${slot}`;
    if (!window.confirm(`Delete “${name}” from Appearance ${slot}? This cannot be undone.`)) return;
    button.disabled = true;
    if (feedback) feedback.textContent = `Deleting ${name}…`;
    try {
      await request(`/api/appearance-presets/${slot}`, {method: "DELETE"});
      if (feedback) feedback.textContent = `Appearance ${slot} deleted.`;
      await refresh();
    } catch (error) { if (feedback) feedback.textContent = error.message; }
    finally { button.disabled = false; }
  }));
  refresh();
});
