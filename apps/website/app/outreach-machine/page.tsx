"use client";
import { useCallback, useRef, useState } from "react";
import { PasteInput } from "@/components/paste-input";
import { ToolHeader, FormPanel, Progress, ResultPanel, ErrorNotice, Icon } from "@/components/tool-ui";
import { LaptopCode } from "@/components/laptop-code";
import { requestScan, requestTranscription, validateMediaUrl } from "@/lib/browser-jobs";
import { APIFY_PUBLIC_ENABLED, DEFAULT_TRANSCRIPTION_MODE } from "@/lib/providers";
import { buildOutreachContext } from "@/lib/outreach-context";

export default function OutreachMachine() {
  const [url, setUrl] = useState("");
  const [mode, setMode] = useState(DEFAULT_TRANSCRIPTION_MODE);
  const [accessCode, setAccessCode] = useState("");
  const [context, setContext] = useState("");
  const [transcriptionStatus, setTranscriptionStatus] = useState("");
  const [profileStatus, setProfileStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const output = useRef<HTMLTextAreaElement>(null);
  const onCode = useCallback((next: string) => setAccessCode(next), []);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const started = performance.now();
    const canonical = validateMediaUrl(url);
    const validationMs = Math.round(performance.now() - started);
    if (!canonical) { setError("Paste a public Instagram Reel or post URL, not a profile URL."); return; }
    setBusy(true); setError(""); setContext(""); setCopied(false);
    let transcriptionMs = 0;
    let scanBranchMs = 0;
    // Both requests start now. Owner resolution and profile scanning run inside the laptop scan branch.
    const transcriptJob = (async () => { const start = performance.now(); try {
      const result = await requestTranscription(canonical, mode, accessCode, setTranscriptionStatus);
      setTranscriptionStatus("Transcript ready"); return result;
    } finally { transcriptionMs = Math.round(performance.now() - start); } })();
    const profileJob = (async () => { const start = performance.now(); try {
      const result = await requestScan("outreach", canonical, accessCode, setProfileStatus);
      setProfileStatus(`Profile ready: @${result.username}`); return result;
    } finally { scanBranchMs = Math.round(performance.now() - start); } })();
    const [transcriptResult, profileResult] = await Promise.allSettled([transcriptJob, profileJob]);
    const transcript = transcriptResult.status === "fulfilled" ? transcriptResult.value : null;
    const scan = profileResult.status === "fulfilled" ? profileResult.value : null;
    const transcriptError = transcriptResult.status === "rejected" ? String(transcriptResult.reason instanceof Error ? transcriptResult.reason.message : "Transcription failed.") : "";
    const scanError = profileResult.status === "rejected" ? String(profileResult.reason instanceof Error ? profileResult.reason.message : "Profile scan failed.") : "";
    setTranscriptionStatus(transcript ? "Transcript ready" : `Transcript unavailable: ${transcriptError}`);
    setProfileStatus(scan ? `Profile ready: @${scan.username}` : `Profile unavailable: ${scanError}`);
    const contextStart = performance.now();
    if (transcript || scan) {
      setContext(buildOutreachContext(canonical, scan, transcript, { scan: scanError, transcript: transcriptError }));
      if (transcriptError || scanError) setError("One part could not finish. The available context is shown below.");
    } else setError(`Both jobs failed. Profile: ${scanError} Transcript: ${transcriptError}`);
    const contextBuildMs = Math.round(performance.now() - contextStart);
    console.info("Outreach timing", { url_validation_ms: validationMs, owner_resolution_ms: scan?.owner_resolution_ms,
      profile_scan_ms: (scan?.scan_metadata?.timing_ms as Record<string, unknown> | undefined)?.total_ms,
      transcription_ms: transcriptionMs, scan_branch_ms: scanBranchMs, context_build_ms: contextBuildMs,
      total_ms: Math.round(performance.now() - started),
    });
    setBusy(false);
  }
  async function copy() {
    try { await navigator.clipboard.writeText(context); setCopied(true); }
    catch { output.current?.select(); setError("The context is selected. Use Copy from your device menu."); }
  }
  return <main id="tool-main" className="flagship"><ToolHeader title="Outreach Machine" description="Combine a profile scan and Reel transcript in one context." icon="layers"/><div className="workspace"><FormPanel><form onSubmit={submit}><span className="section-kicker">START WITH A REEL OR POST</span><label htmlFor="media-url">Instagram Reel or post URL</label><div className="input-row"><PasteInput id="media-url" type="url" required value={url} onChange={setUrl} placeholder="https://www.instagram.com/reel/…" disabled={busy}/></div>{APIFY_PUBLIC_ENABLED && <fieldset className="provider"><legend>Transcribe using</legend><label className="choice"><input type="radio" name="provider" checked={mode === "local"} onChange={() => setMode("local")} disabled={busy}/>Local</label><label className="choice"><input type="radio" name="provider" checked={mode === "apify"} onChange={() => setMode("apify")} disabled={busy}/>Apify</label></fieldset>}<LaptopCode value={accessCode} onChange={onCode} disabled={busy}/><div className="form-actions"><button type="submit" disabled={busy}>{busy ? "Generating…" : "Generate context"}<Icon name="arrow"/></button><button type="button" className="ghost" disabled={busy} onClick={() => setUrl("")}>Clear link</button></div></form><div className="progress parallel-progress" role="status"><div className="progress-heading"><span className="section-kicker">PROGRESS</span><span className="hint">Run together</span></div><Progress title="Profile scan" message={profileStatus.startsWith("Profile unavailable") && !context ? "Could not start" : profileStatus} state={profileStatus.startsWith("Profile ready") ? "done" : profileStatus.startsWith("Profile unavailable") ? "error" : busy ? "working" : "idle"}/><Progress title="Transcription" message={transcriptionStatus.startsWith("Transcript unavailable") && !context ? "Could not start" : transcriptionStatus} state={transcriptionStatus === "Transcript ready" ? "done" : transcriptionStatus.startsWith("Transcript unavailable") ? "error" : busy ? "working" : "idle"}/><Progress title="Combined context" message={context ? "Ready to copy" : busy ? "Waiting for both results" : "Built from your scan and transcript"} state={context ? "done" : error && !busy ? "error" : "idle"}/></div>{error && <ErrorNotice message={error}/>}</FormPanel><ResultPanel id="outreach-context" title="Outreach context" value={context} placeholder="Your combined context will appear here." busy={busy} copied={copied} copy={copy} output={output} clear={()=>{setContext("");setCopied(false);setProfileStatus("");setTranscriptionStatus("");}}/></div><footer className="app-footer"><span><Icon name="computer"/>Local processing</span><span>Profile + transcript → context</span></footer></main>;
}
