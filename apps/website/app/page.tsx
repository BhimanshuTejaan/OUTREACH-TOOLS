"use client";

import { useState, useRef } from "react";

import { ToolHeader, FormPanel, Progress, ResultPanel, ErrorNotice, Icon } from "@/components/tool-ui";

import { LaptopCode } from "@/components/laptop-code";

import { APIFY_PUBLIC_ENABLED, DEFAULT_TRANSCRIPTION_MODE } from "@/lib/providers";

export default function Home() {

 const [url,setUrl]=useState(""),[text,setText]=useState(""),[busy,setBusy]=useState(false),[status,setStatus]=useState(""),[error,setError]=useState(""),[copied,setCopied]=useState(false),[mode,setMode]=useState(DEFAULT_TRANSCRIPTION_MODE),[accessCode,setAccessCode]=useState("");

 const output=useRef<HTMLTextAreaElement>(null);

 const linkInput=useRef<HTMLInputElement>(null);

 function chooseMode(value:string){setMode(value);}

 async function submit(e:React.FormEvent) {

  e.preventDefault();setBusy(true);setError("");setText("");setCopied(false);setStatus("Getting Reel…");

  try {

   const response=await fetch("/api/transcribe",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url,mode,accessCode})});

   const data=await response.json() as {job:string;provider?:string;error?:string};if(!response.ok)throw new Error(data.error||"Could not start transcription.");

   const deadline=Date.now()+2700000;

   setStatus(data.provider==="local"?"Waiting for your laptop… Keep Outreach Machine running.":"Getting Reel…");

   while(Date.now()<deadline) {

    await new Promise(r=>setTimeout(r,3000));

    const result=await fetch("/api/transcribe?job="+encodeURIComponent(data.job));

    const body=await result.json() as {text?:string;error?:string;status?:string};if(!result.ok)throw new Error(body.error||"Transcription failed.");

    if(body.text){setText(body.text);setStatus("");return;}

    setStatus(data.provider==="local"?(body.status==="processing"?"Your laptop is transcribing…":"Waiting for your laptop… Keep Outreach Machine running."):"Transcribing… This may take a minute.");

   }

   throw new Error("This Reel took too long. Please try again shortly.");

  }catch(err){setError(err instanceof Error?err.message:"Something went wrong.");setStatus("");}finally{setBusy(false);}

 }

 async function pasteLink(){try{const pasted=await navigator.clipboard.readText();if(!pasted.trim()){setError("Your clipboard is empty.");return;}setUrl(pasted.trim());setError("");setStatus("Link pasted.");linkInput.current?.focus();}catch{setError("Could not read the clipboard. Tap the link box and use Paste from your device menu.");}}

 async function copy(){
  try {
   await Promise.race([navigator.clipboard.writeText(text),new Promise((_,reject)=>setTimeout(()=>reject(new Error("Copy timed out")),2000))]);
   setCopied(true);
  }catch{
   output.current?.focus();output.current?.select();
   if(document.execCommand("copy")){setCopied(true);return;}
   setError("The transcript is selected. Press Ctrl+C or use your device's Copy command.");
  }
 }
 return <main id="tool-main"><ToolHeader title="Reel transcription" description="Paste a Reel. Get the words, ready to copy." icon="audio"/><div className="workspace"><FormPanel><form onSubmit={submit}><span className="section-kicker">START WITH A REEL</span><label htmlFor="reel">Instagram Reel link</label><div className="input-row"><div className="link-input-wrap"><input ref={linkInput} id="reel" type="url" required value={url} onChange={e=>setUrl(e.target.value)} placeholder="https://www.instagram.com/reel/…" disabled={busy}/><button className="paste-button" type="button" onClick={pasteLink} disabled={busy}>Paste</button></div></div>{APIFY_PUBLIC_ENABLED&&<fieldset className="provider"><legend>Transcribe using</legend><label className="choice"><input type="radio" name="provider" value="local" checked={mode==="local"} onChange={()=>chooseMode("local")} disabled={busy}/>Local</label><label className="choice"><input type="radio" name="provider" value="apify" checked={mode==="apify"} onChange={()=>chooseMode("apify")} disabled={busy}/>Apify</label></fieldset>}{mode==="local"&&<LaptopCode value={accessCode} onChange={setAccessCode} disabled={busy}/>}<div className="form-actions"><button disabled={busy} type="submit">{busy?"Transcribing…":"Transcribe Reel"}<Icon name="arrow"/></button><button className="ghost" type="button" disabled={busy} onClick={()=>{setUrl("");linkInput.current?.focus();}}>Clear link</button></div></form><div className="progress" role="status"><Progress title="Transcription" message={text ? "Transcript ready" : status || "Runs on your computer"} state={busy ? "working" : text ? "done" : error ? "error" : "idle"}/></div>{error&&<ErrorNotice message={error}/>}</FormPanel><ResultPanel id="transcript" title="Transcript" value={text} placeholder="Your transcript will appear here." busy={busy} copied={copied} copy={copy} output={output} clear={()=>{setText("");setCopied(false);setStatus("");}}/></div><footer className="app-footer"><span><Icon name="computer"/>Local processing</span><span>One link. One clear result.</span></footer></main>;

}
