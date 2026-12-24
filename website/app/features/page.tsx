import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface ToolSummary {
  id: string;
  name: string;
  category: string;
  desc: string;
  mobile: string;
  status: string;
}

const tools: ToolSummary[] = [
  // Organize
  { id: "merge-pdf", name: "Merge PDF", category: "Organize PDF", desc: "Combine multiple PDF documents into one.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "split-pdf", name: "Split PDF", category: "Organize PDF", desc: "Divide a PDF by page ranges or extract all pages.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "remove-pages", name: "Remove Pages", category: "Organize PDF", desc: "Delete unwanted pages from a PDF.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "extract-pages", name: "Extract Pages", category: "Organize PDF", desc: "Pull selected pages into a new PDF.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "organize-pages", name: "Organize/Reorder Pages", category: "Organize PDF", desc: "Sort, duplicate, or reorder pages.", mobile: "Offline Feasible", status: "Planned" },
  { id: "scan-to-pdf", name: "Scan to PDF", category: "Organize PDF", desc: "Capture images from mobile camera and compile to PDF.", mobile: "Feasible with Bundle", status: "Planned" },

  // Optimize
  { id: "compress-pdf", name: "Compress PDF", category: "Optimize PDF", desc: "Downsample images and deflate streams to shrink size.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "repair-pdf", name: "Repair PDF", category: "Optimize PDF", desc: "Rebuild corrupted cross-reference tables and recover files.", mobile: "Offline Feasible", status: "Planned" },
  { id: "ocr-pdf", name: "OCR PDF", category: "Optimize PDF", desc: "Generate searchable text layer from scanned documents.", mobile: "Feasible with Bundle", status: "Under Evaluation" },

  // Convert to PDF
  { id: "jpg-to-pdf", name: "JPG to PDF", category: "Convert to PDF", desc: "Convert images to standardized PDF files.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "word-to-pdf", name: "Word to PDF", category: "Convert to PDF", desc: "Convert .docx/.doc to PDF.", mobile: "Cloud Only", status: "Available Online" },
  { id: "powerpoint-to-pdf", name: "PowerPoint to PDF", category: "Convert to PDF", desc: "Convert .pptx/.ppt presentations to PDF slides.", mobile: "Cloud Only", status: "Available Online" },
  { id: "excel-to-pdf", name: "Excel to PDF", category: "Convert to PDF", desc: "Convert .xlsx/.xls spreadsheets to formatted PDF.", mobile: "Cloud Only", status: "Available Online" },
  { id: "html-to-pdf", name: "HTML to PDF", category: "Convert to PDF", desc: "Render HTML documents to PDF with print styles.", mobile: "Under Investigation", status: "Planned" },

  // Convert from PDF
  { id: "pdf-to-jpg", name: "PDF to JPG", category: "Convert from PDF", desc: "Render PDF pages into high-res images.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "pdf-to-word", name: "PDF to Word", category: "Convert from PDF", desc: "Reconstruct layout into editable .docx format.", mobile: "Cloud Only", status: "Available Online" },
  { id: "pdf-to-powerpoint", name: "PDF to PowerPoint", category: "Convert from PDF", desc: "Convert PDF slides to editable PowerPoint format.", mobile: "Cloud Only", status: "Available Online" },
  { id: "pdf-to-excel", name: "PDF to Excel", category: "Convert from PDF", desc: "Extract numerical tables into Excel spreadsheets.", mobile: "Cloud Only", status: "Available Online" },
  { id: "pdf-to-pdfa", name: "PDF to PDF/A", category: "Convert from PDF", desc: "Transform into ISO-compliant long-term archive format.", mobile: "Offline Feasible", status: "Planned" },

  // Edit PDF
  { id: "rotate-pdf", name: "Rotate PDF", category: "Edit PDF", desc: "Rotate pages by 90, 180, or 270 degrees.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "page-numbers", name: "Page Numbers", category: "Edit PDF", desc: "Stamp custom numbering onto headers or footers.", mobile: "Offline Feasible", status: "Planned" },
  { id: "watermark", name: "Watermark", category: "Edit PDF", desc: "Add customizable text or transparent image stamps.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "crop-pdf", name: "Crop PDF", category: "Edit PDF", desc: "Trim margins and remove whitespace.", mobile: "Offline Feasible", status: "Planned" },
  { id: "edit-pdf", name: "Edit PDF", category: "Edit PDF", desc: "Annotate, draw shapes, and add callouts.", mobile: "Offline Feasible", status: "Planned" },
  { id: "pdf-forms", name: "PDF Forms", category: "Edit PDF", desc: "Fill AcroForms or flatten interactive elements.", mobile: "Offline Feasible", status: "Planned" },

  // Security
  { id: "unlock-pdf", name: "Unlock PDF", category: "PDF Security", desc: "Remove passwords given verified credentials.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "protect-pdf", name: "Protect PDF", category: "PDF Security", desc: "Encrypt PDF with AES-256 and custom permissions.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "sign-pdf", name: "Sign PDF", category: "PDF Security", desc: "Apply cryptographic digital signatures or drawn marks.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "redact-pdf", name: "Redact PDF", category: "PDF Security", desc: "Permanently scrub underlying vector text and raster data.", mobile: "Offline Feasible", status: "Under Evaluation" },
  { id: "compare-pdf", name: "Compare PDF", category: "PDF Security", desc: "Side-by-side diff between two document revisions.", mobile: "Offline Feasible", status: "Planned" },

  // Intelligence
  { id: "ai-summarizer", name: "AI Summarizer", category: "PDF Intelligence", desc: "Generate key takeaways and summaries with user consent.", mobile: "Feasible with Bundle", status: "Planned" },
  { id: "translate-pdf", name: "Translate PDF", category: "PDF Intelligence", desc: "Translate text preserving visual layout.", mobile: "Feasible with Bundle", status: "Planned" },
  { id: "pdf-to-markdown", name: "PDF to Markdown", category: "PDF Intelligence", desc: "Convert text and tables into clean CommonMark.", mobile: "Offline Feasible", status: "Under Evaluation" },
];

export default function FeaturesPage() {
  const categories = Array.from(new Set(tools.map((t) => t.category)));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      <div className="text-center max-w-3xl mx-auto mb-16">
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">Complete 33-Tool Inventory</h1>
        <p className="mt-4 text-zinc-600 dark:text-zinc-400">
          Startup-PDF targets 33 distinct operations. In Phase 1, all tools are cataloged with strict
          feasibility ratings and contract specifications. No tool is falsely represented as completed.
        </p>
      </div>

      <div className="space-y-12">
        {categories.map((category) => (
          <div key={category}>
            <h2 className="text-xl font-bold text-brand-600 mb-6 border-b pb-2 dark:border-zinc-800">
              {category}
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {tools
                .filter((t) => t.category === category)
                .map((tool) => (
                  <Card key={tool.id}>
                    <CardHeader>
                      <div className="flex items-center justify-between mb-2">
                        <CardTitle className="text-base">{tool.name}</CardTitle>
                        <span className="text-xs px-2 py-0.5 rounded bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                          {tool.status}
                        </span>
                      </div>
                      <CardDescription>{tool.desc}</CardDescription>
                      <div className="mt-4 pt-3 border-t border-zinc-100 dark:border-zinc-800 text-xs text-zinc-500">
                        Execution: <span className="font-medium text-zinc-700 dark:text-zinc-300">{tool.mobile}</span>
                      </div>
                    </CardHeader>
                  </Card>
                ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
