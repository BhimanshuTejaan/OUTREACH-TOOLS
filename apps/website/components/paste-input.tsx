"use client";
import { useRef, useState, type InputHTMLAttributes } from "react";

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, "onChange" | "value"> & {
  value: string;
  onChange: (value: string) => void;
  pasteLabel?: string;
};
export function PasteInput({ value, onChange, pasteLabel = "Paste link", ...props }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState("");
  async function paste() {
    try {
      const text = (await navigator.clipboard.readText()).trim();
      if (!text) { setMessage("Your clipboard is empty."); return; }
      onChange(text); setMessage(""); input.current?.focus();
    } catch {
      input.current?.focus();
      setMessage("Tap and hold the field to paste, or press Ctrl+V on your computer.");
    }
  }
  return <div className="paste-field"><div className="link-input-wrap">
    <input {...props} ref={input} value={value} onChange={event => { onChange(event.target.value); setMessage(""); }}/>
    <button type="button" className="paste-button" aria-label={pasteLabel} disabled={props.disabled} onClick={paste}>Paste</button>
  </div>{message && <p className="hint" role="status">{message}</p>}</div>;
}
