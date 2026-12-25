import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getCategories, getToolsByCategory } from "@/lib/catalog";

const MOBILE_LABELS: Record<string, string> = {
  available: "Available",
  in_development: "In development",
  temporarily_unavailable: "Temporarily unavailable",
  planned: "Not available",
};

export default function FeaturesPage() {
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      <div className="text-center max-w-3xl mx-auto mb-16">
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">Complete 33-Tool Inventory</h1>
        <p className="mt-4 text-zinc-600 dark:text-zinc-400">
          Startup-PDF covers 33 tools. A tool is shown as ready only after it has passed tests on
          real files.
        </p>
      </div>

      <div className="space-y-12">
        {getCategories().map((category) => (
          <div key={category.id}>
            <h2 className="text-xl font-bold text-brand-600 mb-6 border-b pb-2 dark:border-zinc-800">
              {category.label}
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {getToolsByCategory(category.id).map((tool) => (
                <Card key={tool.id}>
                  <CardHeader>
                    <div className="flex items-center justify-between mb-2">
                      <CardTitle className="text-base">{tool.name}</CardTitle>
                      <span className="text-xs px-2 py-0.5 rounded bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                        {tool.capabilityBadgeText}
                      </span>
                    </div>
                    <CardDescription>{tool.description}</CardDescription>
                    <div className="mt-4 pt-3 border-t border-zinc-100 dark:border-zinc-800 text-xs text-zinc-500">
                      Mobile app:{" "}
                      <span className="font-medium text-zinc-700 dark:text-zinc-300">
                        {MOBILE_LABELS[tool.platformStatus.mobile]}
                      </span>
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
