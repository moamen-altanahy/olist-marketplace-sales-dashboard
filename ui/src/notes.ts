import { byId, esc, money } from "./format.js";
import type { ErrorBody, StateNote, StateNotesResponse } from "./types.js";

const EMPTY = '<p class="nempty">لا ملاحظات بعد.</p>';

function noteHtml(note: StateNote): string {
  const meta = `${esc(note.state)} · ${esc(note.orders)} طلب · ${money(note.revenue)}`;
  const when = esc((note.created_at || "").slice(0, 10));
  return (
    '<div class="nitem">' +
    `<div class="nmeta"><span>${meta}</span><span>${when}</span></div>` +
    `<div class="nbody">${esc(note.body)}</div>` +
    "</div>"
  );
}

export async function show(): Promise<void> {
  try {
    const response = await fetch("/api/state-notes");
    const data = (await response.json()) as StateNotesResponse;
    const notes = data.notes ?? [];
    const host = byId("nlist");
    host.innerHTML = notes.length ? notes.map(noteHtml).join("") : EMPTY;
  } catch {
    /* the panel keeps whatever it showed: a failed refresh should not wipe the list */
  }
}

async function save(): Promise<void> {
  const message = byId("nmsg");
  message.textContent = "";
  const payload = {
    state: byId<HTMLSelectElement>("nstate").value,
    body: byId<HTMLInputElement>("nbody").value,
  };
  try {
    const response = await fetch("/api/state-notes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const error = (await response.json()) as ErrorBody;
      throw new Error(error.detail ?? "error");
    }
    byId<HTMLInputElement>("nbody").value = "";
    await show();
  } catch (error) {
    message.textContent = "تعذر الحفظ: " + (error instanceof Error ? error.message : String(error));
  }
}

export function bind(): void {
  byId("nsave").addEventListener("click", () => {
    void save();
  });
}
