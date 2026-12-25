import { Metadata } from "next";
import { WorkspaceView } from "@/components/workspace/workspace-view";

export const metadata: Metadata = {
  title: "Online PDF Workspace — Startup-PDF",
  description:
    "Merge, split, convert, protect and edit PDF files online. Uploads are deleted automatically.",
};

export default function WorkspacePage() {
  return <WorkspaceView initialToolId="rotate-pdf" allowToolSwitching={true} />;
}
