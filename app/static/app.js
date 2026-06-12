/* Canonical client state + URL sync + dialog management.
   The server is a pure (slot, step, state) -> HTML function; every HTMX
   request carries the serialized state via hx-vals, and mutating responses
   send back an HX-Trigger slotUpdate patch that we fold in here. */

let buildState = null;

function serializeBuild() {
  return btoa(JSON.stringify(buildState))
    .replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

function syncUrl() {
  const url = new URL(location);
  url.searchParams.set("b", serializeBuild());
  history.replaceState(null, "", url);
}

document.addEventListener("DOMContentLoaded", () => {
  buildState = window.__initialState;
  syncUrl();

  document.getElementById("class-select").addEventListener("change", (e) => {
    const hasSelections = Object.keys(buildState.slots).length > 0;
    if (hasSelections && !confirm("Switching class clears your current build. Continue?")) {
      e.target.value = buildState.cls;
      return;
    }
    location.href = "/?cls=" + e.target.value;
  });

  document.getElementById("share-btn").addEventListener("click", async () => {
    syncUrl();
    await navigator.clipboard.writeText(location.href);
    toast("Build link copied");
  });
});

/* Server-driven state patches:
   HX-Trigger: {"slotUpdate": {slot_id, patch, clear, close}} */
document.addEventListener("slotUpdate", (e) => {
  const { slot_id, patch, clear, close } = e.detail;
  if (patch === null) delete buildState.slots[slot_id];
  else buildState.slots[slot_id] = patch;
  (clear || []).forEach((id) => delete buildState.slots[id]);
  syncUrl();
  refreshTile(slot_id);
  (clear || []).forEach(refreshTile);
  if (close) closeEditor();
});

function refreshTile(slotId) {
  htmx.ajax("POST", "/tile/" + slotId, {
    target: "#tile-" + slotId, swap: "outerHTML",
    values: { b: serializeBuild() },
  });
}

/* ---------- dialog ---------- */
const editor = () => document.getElementById("slot-editor");

function openEditor(title) {
  document.getElementById("se-title").textContent = title;
  if (!editor().open) editor().showModal();
  const search = editor().querySelector("input[type=search]");
  if (search) search.focus();
}

function closeEditor() {
  editor().close();
}

/* Keyboard: Enter/Space activates slot tiles (divs, not buttons). */
document.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.classList?.contains("tile")) {
    e.preventDefault();
    e.target.click();
  }
});

/* Esc = back one screen when a back target exists, else close (native). */
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !editor().open) return;
  const back = editor().querySelector("[data-esc-back]");
  if (back) {
    e.preventDefault();
    back.click();
  }
});

/* Re-focus search + wire client-side filtering after every fragment swap. */
document.addEventListener("htmx:afterSwap", (e) => {
  if (!editor().contains(e.target)) return;
  const search = e.target.querySelector("input[type=search]");
  if (search) {
    search.focus();
    const items = [...e.target.querySelectorAll("[data-search]")];
    const emptyEl = e.target.querySelector(".empty-state");
    let t = null;
    search.addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => {
        const q = search.value.trim().toLowerCase();
        let shown = 0;
        for (const el of items) {
          const hit = !q || el.dataset.search.includes(q);
          el.hidden = !hit;
          if (hit) shown++;
        }
        if (emptyEl) emptyEl.hidden = shown > 0;
      }, 80);
    });
  }
});

/* ---------- errors ---------- */
document.addEventListener("htmx:responseError", () => toast("Something went wrong — try again"));
document.addEventListener("htmx:sendError", () => toast("Network error — try again"));

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(el._t);
  el._t = setTimeout(() => (el.hidden = true), 2200);
}
