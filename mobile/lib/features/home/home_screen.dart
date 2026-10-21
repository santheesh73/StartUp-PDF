import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    final coreTools = [
      (
        id: 'merge-pdf',
        title: 'Merge PDF',
        subtitle: 'Combine multiple documents into one',
        icon: Icons.call_merge,
        route: '/tools/merge-pdf',
        color: Colors.redAccent,
      ),
      (
        id: 'split-pdf',
        title: 'Split PDF',
        subtitle: 'Divide into single pages or ranges',
        icon: Icons.content_cut,
        route: '/tools/split-pdf',
        color: Colors.deepOrange,
      ),
      (
        id: 'remove-pages',
        title: 'Remove Pages',
        subtitle: 'Delete unwanted pages from PDF',
        icon: Icons.delete_sweep,
        route: '/tools/remove-pages',
        color: Colors.pink,
      ),
      (
        id: 'extract-pages',
        title: 'Extract Pages',
        subtitle: 'Export specific pages to PDF',
        icon: Icons.copy,
        route: '/tools/extract-pages',
        color: Colors.indigo,
      ),
      (
        id: 'organize-pages',
        title: 'Organize Pages',
        subtitle: 'Reorder and permute page sequences',
        icon: Icons.grid_view,
        route: '/tools/organize-pages',
        color: Colors.teal,
      ),
      (
        id: 'rotate-pdf',
        title: 'Rotate PDF',
        subtitle: 'Rotate pages 90°, 180°, or 270°',
        icon: Icons.rotate_right,
        route: '/tools/rotate-pdf',
        color: Colors.blue,
      ),
    ];

    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'Startup-PDF',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.info_outline),
            tooltip: 'Phase 4 System Architecture',
            onPressed: () => _showPhaseInfoDialog(context),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16.0),
          children: [
            // Offline Privacy Banner
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: theme.colorScheme.primaryContainer.withOpacity(0.4),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: theme.colorScheme.primary.withOpacity(0.3),
                ),
              ),
              child: Row(
                children: [
                  Icon(
                    Icons.shield_outlined,
                    size: 36,
                    color: theme.colorScheme.primary,
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '100% Offline PDF Architecture',
                          style: theme.textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Local processing by design. Documents never leave your device without explicit user action.',
                          style: theme.textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            // Core Offline Tools Section
            Text(
              'Core Offline PDF Tools',
              style: theme.textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 10),
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                childAspectRatio: 1.5,
                crossAxisSpacing: 10,
                mainAxisSpacing: 10,
              ),
              itemCount: coreTools.length,
              itemBuilder: (context, index) {
                final tool = coreTools[index];
                return Card(
                  clipBehavior: Clip.antiAlias,
                  child: InkWell(
                    onTap: () => context.push(tool.route),
                    child: Padding(
                      padding: const EdgeInsets.all(12.0),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Row(
                            children: [
                              CircleAvatar(
                                radius: 14,
                                backgroundColor: tool.color.withOpacity(0.2),
                                child: Icon(tool.icon,
                                    size: 16, color: tool.color),
                              ),
                              const Spacer(),
                              const Icon(Icons.arrow_forward_ios,
                                  size: 12, color: Colors.grey),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Text(
                            tool.title,
                            style: const TextStyle(
                                fontWeight: FontWeight.bold, fontSize: 13),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          Text(
                            tool.subtitle,
                            style: theme.textTheme.bodySmall
                                ?.copyWith(fontSize: 10),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
            const SizedBox(height: 20),

            // Workspaces & Inspection
            Text(
              'Inspection & Catalog Workspaces',
              style: theme.textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 10),
            Card(
              child: ListTile(
                leading: const CircleAvatar(
                  backgroundColor: Colors.redAccent,
                  child: Icon(Icons.picture_as_pdf, color: Colors.white),
                ),
                title: const Text('PDF Document & Engine Workspace'),
                subtitle: const Text(
                    'Inspect metadata, preview pages, and run local operations'),
                trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                onTap: () => context.push('/viewer'),
              ),
            ),
            const SizedBox(height: 8),
            Card(
              child: ListTile(
                leading: const CircleAvatar(
                  backgroundColor: Colors.blueAccent,
                  child: Icon(Icons.grid_view_rounded, color: Colors.white),
                ),
                title: const Text('All 33 PDF Tools Catalog'),
                subtitle: const Text(
                    'Browse status & feasibility across all 8 canonical categories'),
                trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                onTap: () => context.push('/tools'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _showPhaseInfoDialog(BuildContext context) {
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Startup-PDF — Phase 4 Core Offline Tools'),
        content: const Text(
          'Phase 4 implements six production-grade local PDF organization tools:\n\n'
          '• Merge PDF (combine multiple documents)\n'
          '• Split PDF (burst to single pages or custom ranges)\n'
          '• Remove Pages (delete pages with non-empty guard)\n'
          '• Extract Pages (subsets, custom order, separate files)\n'
          '• Organize/Reorder Pages (visual drag/shift permutation)\n'
          '• Rotate PDF (90°/180°/270° all, odd, even, custom)\n\n'
          'Zero network transmission; 100% offline pure Dart ISO 32000-1 processing.\n'
          'Non-destructive: original files are never altered or deleted.\n'
          'Deep output validation: %PDF- header, xref table, /Catalog, and page counts verified on every run.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }
}
