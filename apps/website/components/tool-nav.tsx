"use client";

import { usePathname } from "next/navigation";

import { Icon } from "@/components/tool-ui";


export function ToolNav() {

 const pathname = usePathname();

 const tools = [{ href: "/", name: "Transcription", icon: "audio" }, { href: "/instagram-scraper", name: "Instagram Scraper", icon: "profile" }, { href: "/outreach-machine", name: "Outreach Machine", icon: "layers" }] as const;

 return <header className="app-header"><div className="header-inner"><a className="brand" href="/outreach-machine" aria-label="Outreach Machine"><span className="brand-mark"><Icon name="layers"/></span><span>Outreach Machine</span></a><nav className="tool-nav" aria-label="Tools">{tools.map(tool => <a key={tool.href} href={tool.href} aria-current={pathname === tool.href ? "page" : undefined}><Icon name={tool.icon}/><span>{tool.name}</span></a>)}</nav></div></header>;

}
