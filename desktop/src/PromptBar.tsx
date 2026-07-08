import { useState } from "react";

export type Mode = "auto" | "quick" | "crew" | "council";
const MODES: Mode[] = ["auto", "quick", "crew", "council"];

export function PromptBar({
  onSend,
  busy,
}: {
  onSend: (prompt: string, mode: Mode) => void;
  busy: boolean;
}) {
  const [text, setText] = useState("");
  const [mode, setMode] = useState<Mode>("auto");

  function submit() {
    const t = text.trim();
    if (!t || busy) return;
    // Force-mode prefixes the backend router understands.
    const prompt = mode === "auto" ? t : `/${mode} ${t}`;
    onSend(prompt, mode);
    setText("");
  }

  return (
    <div className="promptbar">
      <div className="inner">
        <div className="modes">
          {MODES.map((m) => (
            <button
              key={m}
              className={m === mode ? "active" : ""}
              onClick={() => setMode(m)}
            >
              {m[0].toUpperCase() + m.slice(1)}
            </button>
          ))}
        </div>
        <textarea
          rows={1}
          placeholder="Give the Captain an order…"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
        />
        <button className="send" onClick={submit} disabled={busy || !text.trim()}>
          {busy ? "Sailing…" : "Send ⚓"}
        </button>
      </div>
    </div>
  );
}
