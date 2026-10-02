"use client";

import { useCallback, useRef, useState } from "react";

import { PasteInput } from "@/components/paste-input";

import { ToolHeader, FormPanel, Progress, ResultPanel, ErrorNotice, Icon } from "@/components/tool-ui";

import { LaptopCode } from "@/components/laptop-code";

import { requestScan } from "@/lib/browser-jobs";



export default function InstagramScraper() {

  const [value, setValue] = useState("");

  const [accessCode, setAccessCode] = useState("");

  const [report, setReport] = useState("");

  const [status, setStatus] = useState("");

  const [error, setError] = useState("");

  const [busy, setBusy] = useState(false);

  const [copied, setCopied] = useState(false);

  const output = useRef<HTMLTextAreaElement>(null);

  const onCode = useCallback((next: string) => setAccessCode(next), []);

  async function submit(event: React.FormEvent) {

    event.preventDefault();

    setBusy(true); setError(""); setReport(""); setCopied(false);

    try {

      const result = await requestScan("profile", value, accessCode, setStatus);

      setReport(result.report || "The laptop returned no report.");

      setStatus("Light Scan complete.");

    } catch (exc) { setError(exc instanceof Error ? exc.message : "Could not complete the scan."); setStatus(""); }

    finally { setBusy(false); }

  }

  async function copy() {

    try { await navigator.clipboard.writeText(report); setCopied(true); }

    catch { output.current?.select(); setError("The report is selected. Use Copy from your device menu."); }

  }

  return <main id="tool-main"><ToolHeader title="Instagram Scraper" description="A clear snapshot of a public Instagram profile." icon="profile"/><div className="workspace"><FormPanel><form onSubmit={submit}><span className="section-kicker">START WITH A PROFILE</span><label htmlFor="profile">Instagram username or profile URL</label><div className="input-row"><PasteInput id="profile" value={value} onChange={setValue} placeholder="@username or Instagram profile link" required disabled={busy}/></div><p className="hint">Light Scan · up to 12 recent items</p><LaptopCode value={accessCode} onChange={onCode} disabled={busy}/><div className="form-actions"><button type="submit" disabled={busy}>{busy ? "Scanning…" : "Scan profile"}<Icon name="arrow"/></button><button type="button" className="ghost" disabled={busy} onClick={() => setValue("")}>Clear link</button></div></form><div className="progress" role="status"><Progress title="Profile scan" message={status || "Runs on your computer"} state={busy ? "working" : report ? "done" : error ? "error" : "idle"}/></div>{error && <ErrorNotice message={error}/>}</FormPanel><ResultPanel id="scan-report" title="Profile report" value={report} placeholder="Your profile report will appear here." busy={busy} copied={copied} copy={copy} output={output} clear={()=>{setReport("");setCopied(false);setStatus("");}}/></div><footer className="app-footer"><span><Icon name="computer"/>Local processing</span><span>Public profiles · Light Scan</span></footer></main>;

}
