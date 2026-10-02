import type { QueueDatabase } from "@/lib/queue-database";
import { APIFY_PUBLIC_ENABLED, DEFAULT_TRANSCRIPTION_MODE } from "@/lib/providers";
import { env } from "@/lib/runtime-env";
import { ensureLocalJobsTable } from "@/lib/local-jobs";
import { laptopTarget } from "@/lib/local-access";
const reply=(body:unknown,status=200)=>Response.json(body,{status,headers:{"Cache-Control":"no-store"}});
function token(){return (env as unknown as Record<string,string>).APIFY_API_TOKEN||process.env.APIFY_API_TOKEN||"";}
async function api<T>(path:string,options:RequestInit={}):Promise<T> {
 const response=await fetch("https://api.apify.com/v2/"+path,{...options,headers:{Authorization:"Bearer "+token(),"Content-Type":"application/json"},signal:AbortSignal.timeout(25000)});
 if(!response.ok) {
  if(response.status===401)throw new Error("The Apify API key is invalid. Please update the server configuration.");
  if(response.status===402||response.status===403)throw new Error("Apify could not run this request. Check your account credits and Actor access.");
  if(response.status===429)throw new Error("Too many requests. Please wait a moment and try again.");
  throw new Error("The transcription service is temporarily unavailable. Please try again.");
 }
 return response.json() as Promise<T>;
}
async function signature(value:string) {
 const key=await crypto.subtle.importKey("raw",new TextEncoder().encode(token()),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
 const bytes=new Uint8Array(await crypto.subtle.sign("HMAC",key,new TextEncoder().encode(value)));
 return Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
}
export async function POST(request:Request) {
 try {
  if(request.headers.get("origin")&&request.headers.get("origin")!==new URL(request.url).origin)return reply({error:"Request origin not allowed."},403);
  const raw=await request.text();if(raw.length>4096)return reply({error:"Please enter an Instagram Reel link."},400);
  let payload:{url?:string;mode?:string;accessCode?:string};
  try{payload=JSON.parse(raw);}catch{return reply({error:"Please enter a valid Instagram Reel link."},400);}
  let url:URL;
  try{url=new URL(payload.url||"");}catch{return reply({error:"Please enter a valid Instagram Reel link."},400);}
  const match=url.pathname.match(/^\/(reel|reels|p)\/([A-Za-z0-9_-]+)\/?$/);
  if(url.protocol!=="https:"||!["instagram.com","www.instagram.com","m.instagram.com"].includes(url.hostname)||!match||url.port||url.username||url.password)return reply({error:"Paste a public Instagram Reel link, such as https://www.instagram.com/reel/ABC123/."},400);
  const mode=payload.mode||DEFAULT_TRANSCRIPTION_MODE;
  if(mode!=="local"&&mode!=="apify")return reply({error:"Choose local transcription."},400);
  if(mode==="apify"&&!APIFY_PUBLIC_ENABLED)return reply({error:"Apify is currently unavailable. Use your computer and laptop access code."},403);
  if(mode==="local"){
   const target=await laptopTarget(payload.accessCode||"");
   if(!target)return reply({error:"That laptop access code is incorrect. Copy the code shown in your laptop app."},403);
   if(!target.online)return reply({error:"Your computer is offline. Start Outreach Machine on your PC and try again."},409);
   const db=(env as unknown as {DB?:QueueDatabase}).DB;
   if(!db)return reply({error:"The website's local queue is not configured yet."},503);
   await ensureLocalJobsTable(db);
   const now=Date.now();
   await db.prepare("DELETE FROM local_jobs WHERE created_at < ?").bind(now-24*60*60*1000).run();
   const id=crypto.randomUUID();
   await db.prepare("INSERT INTO local_jobs (id,reel_url,status,created_at,updated_at,device_id) VALUES (?,?, 'queued', ?, ?, ?)")
    .bind(id,"https://www.instagram.com/"+(match[1]==="p"?"p":"reel")+"/"+match[2]+"/",now,now,target.deviceId).run();
   return reply({job:"local."+id,provider:"local"},202);
  }
  if(!token())return reply({error:"Transcription is not connected yet. The owner must configure the Apify API key."},503);
  const run=await api<{data:{id:string}}>("acts/apify~instagram-reel-scraper/runs?timeout=300&maxTotalChargeUsd=0.50",{method:"POST",body:JSON.stringify({username:["https://www.instagram.com/"+(match[1]==="p"?"p":"reel")+"/"+match[2]+"/"],resultsLimit:1,includeTranscript:true})});
  const value=run.data.id+"."+Date.now();
  return reply({job:value+"."+await signature(value)},202);
 }catch{return reply({error:"Could not start transcription. Please try again."},502);}
}
export async function GET(request:Request) {
 try {
  const job=new URL(request.url).searchParams.get("job")||"";
  if(job.startsWith("local.")){
   const id=job.slice(6);
   if(!/^[0-9a-f-]{36}$/i.test(id))return reply({error:"This request has expired. Please transcribe the Reel again."},400);
   const db=(env as unknown as {DB?:QueueDatabase}).DB;
   if(!db)return reply({error:"The website's local queue is not configured yet."},503);
   await ensureLocalJobsTable(db);
   const row=await db.prepare("SELECT status, transcript, error FROM local_jobs WHERE id=? AND created_at>?").bind(id,Date.now()-24*60*60*1000).first<{status:string;transcript:string|null;error:string|null}>();
   if(!row)return reply({error:"This request has expired. Please transcribe the Reel again."},404);
   if(row.status==="complete")return reply({text:row.transcript||""});
   if(row.status==="failed")return reply({error:row.error||"Your laptop could not transcribe this Reel."},422);
   return reply({pending:true,provider:"local",status:row.status});
  }
  if(!token())return reply({error:"Transcription is not connected yet."},503);
  const [id,time,sig]=job.split(".");
  if(!/^[a-zA-Z0-9]+$/.test(id||"")||!/^\d+$/.test(time||"")||Date.now()-Number(time)>3600000||Number(time)>Date.now()||sig!==await signature(id+"."+time))return reply({error:"This request has expired. Please transcribe the Reel again."},400);
  const run=(await api<{data:{status:string,defaultDatasetId:string}}>("actor-runs/"+id)).data;
  if(["READY","RUNNING"].includes(run.status))return reply({pending:true});
  if(run.status!=="SUCCEEDED")return reply({error:"This Reel could not be transcribed. It may be unavailable, or your Apify credits may have run out."},422);
  const rows=await api<Array<{transcript?:string|{text:string}|Array<{text?:string}>}>>("datasets/"+run.defaultDatasetId+"/items?clean=true&limit=1");
  const item=rows[0];
  const transcript=item?.transcript;
  const text=typeof transcript==="string"?transcript:Array.isArray(transcript)?transcript.map(s=>s.text||"").join(" "):transcript?.text||"";
  if(!text.trim())return reply({error:"No spoken transcript was returned. Make sure this is a public Reel with audible speech."},422);
  return reply({text:text.trim()});
 }catch{return reply({error:"Could not retrieve the transcription. Please try again shortly."},502);}
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
