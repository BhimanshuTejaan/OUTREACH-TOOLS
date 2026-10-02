"use client";
import { useEffect, useState } from "react";
import { PasteInput } from "@/components/paste-input";

export function LaptopCode({ value, onChange, disabled }: { value: string; onChange: (value: string) => void; disabled?: boolean }) {
  const [remember, setRemember] = useState(false);
  useEffect(() => {
    let cancelled = false;
    try {
      const saved = localStorage.getItem("reel-transcriber-laptop-code");
      if (saved) queueMicrotask(() => { if (!cancelled) { onChange(saved); setRemember(true); } });
    } catch { /* optional storage */ }
    return () => { cancelled = true; };
  }, [onChange]);
  function update(next: string) {
    onChange(next);
    try { if (remember) { if (next) localStorage.setItem("reel-transcriber-laptop-code", next); else localStorage.removeItem("reel-transcriber-laptop-code"); } } catch { /* optional */ }
  }
  function toggle(next: boolean) {
    setRemember(next);
    try { if (next && value) localStorage.setItem("reel-transcriber-laptop-code", value);
      else if (!next) localStorage.removeItem("reel-transcriber-laptop-code"); } catch { /* optional */ }
  }
  return <div className="pairing"><span className="section-kicker">YOUR COMPUTER</span><label htmlFor="access-code">Laptop access code</label>
    <PasteInput id="access-code" pasteLabel="Paste laptop access code" type="password" autoComplete="off" required minLength={24} value={value}
      onChange={update} placeholder="Paste your laptop code" disabled={disabled}/>
    <label className="remember"><input type="checkbox" checked={remember} onChange={event => toggle(event.target.checked)} disabled={disabled}/>
      Remember this code on this device</label>
    <p>Copy the code from your Outreach Machine app. Keep the app running on your computer.</p>
  </div>;
}
