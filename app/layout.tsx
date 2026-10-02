import type { Metadata } from "next";

import "./globals.css";

import { ToolNav } from "@/components/tool-nav";

// Vinext's client-side Link navigation leaves these routes on the current page.


export const metadata: Metadata={title:"Creator Tools",description:"Transcribe Reels, scan Instagram profiles, and prepare outreach context.",icons:{icon:"/favicon.svg"}};

export default function RootLayout({children}:Readonly<{children:React.ReactNode}>){return <html lang="en"><body><a className="skip-link" href="#tool-main">Skip to tool</a><ToolNav/>{children}</body></html>;}
