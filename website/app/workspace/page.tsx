import { Metadata } from "next";
import { WorkspaceView } from "@/components/workspace/workspace-view";

export const metadata: Metadata = {
  title: "Online PDF Workspace — Startup-PDF",
  description:
    "Private, contract-validated online PDF manipulation tools. Rotate pages and manage documents with zero tracking.",
};

export default function WorkspacePage() {
  return <WorkspaceView initialToolId="rotate-pdf" allowToolSwitching={true} />;
}
