"use client";

import { type ReactNode, type RefObject } from "react";

export function Icon({ name }: { name: "arrow" | "copy" | "check" | "audio" | "profile" | "layers" | "computer" }) {

  const paths = { arrow: "M4 12h16m-6-6 6 6-6 6", copy: "M9 9h11v11H9zM15 9V4H4v11h5", check: "m5 12 4 4L19 6", audio: "M5 9v6m5-11v16m5-13v10m5-7v4", profile: "M8 8a4 4 0 1 0 8 0 4 4 0 1 0-8 0M4 21v-2a8 8 0 0 1 16 0v2", layers: "m12 3 9 5-9 5-9-5 9-5m-9 10 9 5 9-5m-18 5 9 5 9-5", computer: "M3 4h18v13H3zM8 21h8m-4-4v4" };

  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]}/></svg>;

}

export function ToolHeader({ title, description, icon }: { title: string; description: string; icon: "audio" | "profile" | "layers" }) {

 return <header className="page-heading"><div className="eyebrow"><Icon name={icon}/>CREATOR TOOLS</div><h1>{title}</h1><p>{description}</p></header>;

}

export function Progress({ title, message, state = "idle" }: { title: string; message?: string; state?: "idle" | "working" | "done" | "error" }) {

 return <div className={`progress-item ${state}`}><span className="progress-marker" aria-hidden="true">{state === "done" ? <Icon name="check"/> : state === "error" ? "!" : <span/>}</span><div><strong>{title}</strong><p>{message || "Ready when you are"}</p></div>{state === "working" && <span className="activity-line" aria-hidden="true"/>}</div>;

}

export function ResultPanel({ id, title, value, placeholder, busy, copied, copy, clear, output }: {

 id: string; title: string; value: string; placeholder: string; busy: boolean; copied: boolean;

 copy: () => void; clear: () => void; output: RefObject<HTMLTextAreaElement | null>;

}) {

 return <section className={`result-panel ${value ? "has-result" : "empty"}`} aria-busy={busy}>

  <div className="result-heading"><div><span className="section-kicker">OUTPUT</span><label htmlFor={id}>{title}</label></div><span className="result-state">{busy ? "In progress" : value ? "Ready" : "Waiting"}</span></div>

  <div className="document-wrap"><textarea ref={output} id={id} readOnly value={value} placeholder={placeholder}/></div>

  <div className="result-actions"><span className="hint">{value ? "Ready to use. Copy the full text." : "Your result stays here until you clear it."}</span><div><button type="button" className="ghost" disabled={!value || busy} onClick={clear}>Clear result</button><button type="button" className={`secondary copy-action ${copied ? "copied" : ""}`} onClick={copy} disabled={!value || busy}><Icon name={copied ? "check" : "copy"}/>{copied ? "Copied" : id === "outreach-context" ? "Copy for ChatGPT" : "Copy text"}</button></div></div>

 </section>;

}

export function FormPanel({ children }: { children: ReactNode }) { return <div className="control-panel">{children}</div>; }


export function ErrorNotice({ message }: { message: string }) {
 const combined = /^Both jobs failed\. Profile: ([\s\S]*?) Transcript: ([\s\S]*)$/.exec(message);
 const detail = combined && combined[1] === combined[2] ? combined[1] : message;
 return <div className="error" role="alert"><strong>Could not complete this request</strong><p>{detail}</p></div>;
}
