import { notFound } from "next/navigation";
import { Metadata } from "next";
import Link from "next/link";
import {
  getAllTools,
  getToolById,
  isConversionTool,
} from "@/lib/catalog";
import { WorkspaceView } from "@/components/workspace/workspace-view";
import { ToolHeader } from "@/components/workspace/tool-header";
import { Laptop, Clock, ArrowRight, ShieldCheck, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ToolPageProps {
  params: {
    toolId: string;
  };
}

export async function generateStaticParams() {
  const tools = getAllTools();
  return tools.map((tool) => ({
    toolId: tool.id,
  }));
}

export async function generateMetadata({ params }: ToolPageProps): Promise<Metadata> {
  const tool = getToolById(params.toolId);
  if (!tool) {
    return { title: "Tool Not Found — Startup-PDF" };
  }

  return {
    title: `${tool.displayName || tool.name} — Startup-PDF`,
    description: tool.description,
  };
}

export default function ToolPage({ params }: ToolPageProps) {
  const tool = getToolById(params.toolId);
  if (!tool) {
    notFound();
  }

  // If tool is verified online or a supported conversion tool, render the focused online workspace
  if (tool.isOnlineSupported || isConversionTool(tool.id)) {
    return (
      <div className="py-6">
        <WorkspaceView initialToolId={tool.id} allowToolSwitching={false} />
      </div>
    );
  }

  // Otherwise, render capability and specification details
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <ToolHeader tool={tool} showBackLink={true} />

      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-8 shadow-sm space-y-8">
        {/* Capability Status Banner */}
        <div className="flex items-start gap-4 p-5 rounded-xl border bg-zinc-50 dark:bg-zinc-800/40 border-zinc-200 dark:border-zinc-700/60">
          <div className="p-3 rounded-xl bg-white dark:bg-zinc-900 text-brand-600 shadow-xs flex-shrink-0">
            {tool.isMobileSupported ? (
              <Laptop className="w-6 h-6 text-blue-600" />
            ) : (
              <Clock className="w-6 h-6 text-amber-600" />
            )}
          </div>
          <div>
            <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
              {tool.isMobileSupported
                ? "Available for 100% Offline Processing in Mobile App"
                : "Engine Integration on Product Roadmap"}
            </h2>
            <p className="mt-1 text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
              {tool.isMobileSupported
                ? "This tool is fully implemented and tested for local, confidential execution in the Startup-PDF Flutter mobile application. Online server processing is currently under evaluation."
                : "This tool is part of our canonical 33-tool specification. Underlying backend processing engines are currently under evaluation."}
            </p>
          </div>
        </div>

        {/* Specification Details Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-400">
              Contract Specifications
            </h3>
            <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 p-4 space-y-2.5 text-xs">
              <div className="flex justify-between py-1 border-b border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-500">Input Formats:</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {tool.inputTypes.join(", ")}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-500">Output Formats:</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {tool.outputTypes.join(", ")}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-500">Batch Processing:</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {tool.supportsBatch ? "Supported" : "Single document"}
                </span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-zinc-500">Preserves Original:</span>
                <span className="font-semibold text-emerald-600">Yes (Non-destructive)</span>
              </div>
            </div>
          </div>

          <div className="space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-400">
              Capabilities & Acceptance
            </h3>
            <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 p-4 space-y-2 text-xs">
              {tool.capabilities && tool.capabilities.length > 0 ? (
                <ul className="space-y-1.5">
                  {tool.capabilities.map((cap, i) => (
                    <li key={i} className="flex items-center gap-2 text-zinc-700 dark:text-zinc-300">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                      <span>{cap}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-zinc-400">Standard PDF transformation</p>
              )}
            </div>
          </div>
        </div>

        {/* Candidate Engines & Licensing */}
        {(tool.candidateEngines || tool.licensingAndSecurityNotes) && (
          <div className="p-4 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200/60 dark:border-zinc-700/60 text-xs space-y-2">
            {tool.candidateEngines && (
              <p className="text-zinc-600 dark:text-zinc-400">
                <strong className="text-zinc-900 dark:text-zinc-100">Evaluated Engines: </strong>
                {tool.candidateEngines.join(", ")}
              </p>
            )}
            {tool.licensingAndSecurityNotes && (
              <p className="text-zinc-500 leading-relaxed">
                <strong className="text-zinc-700 dark:text-zinc-300">Compliance: </strong>
                {tool.licensingAndSecurityNotes}
              </p>
            )}
          </div>
        )}

        {/* Call to Actions */}
        <div className="pt-4 border-t border-zinc-200 dark:border-zinc-800 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs text-zinc-500">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            <span>Zero tracking &bull; Open specification</span>
          </div>

          <div className="flex items-center gap-3">
            {tool.isMobileSupported && (
              <Link href="/download">
                <Button className="flex items-center gap-2">
                  <Laptop className="w-4 h-4" />
                  <span>Get Mobile App</span>
                </Button>
              </Link>
            )}
            <Link href="/workspace">
              <Button variant="outline" className="flex items-center gap-2">
                <span>Try Online Rotate PDF</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
