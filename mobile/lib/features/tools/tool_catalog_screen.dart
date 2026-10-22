import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../../data/local/tool_catalog_data.dart';
import '../../domain/models/tool.dart';
import '../../shared/components/category_pills.dart';
import '../../shared/components/tool_card.dart';

class ToolCatalogScreen extends StatefulWidget {
  const ToolCatalogScreen({super.key});

  @override
  State<ToolCatalogScreen> createState() => _ToolCatalogScreenState();
}

class _ToolCatalogScreenState extends State<ToolCatalogScreen> {
  ToolCategory? _selectedCategory;

  @override
  Widget build(BuildContext context) {
    const allTools = ToolCatalogData.allTools;
    final filteredTools = _selectedCategory == null
        ? allTools
        : allTools.where((t) => t.category == _selectedCategory).toList();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Tool Catalog (33 Planned)'),
      ),
      body: Column(
        children: [
          const SizedBox(height: 8),
          CategoryPills(
            selectedCategory: _selectedCategory,
            onCategorySelected: (cat) {
              setState(() {
                _selectedCategory = cat;
              });
            },
          ),
          const SizedBox(height: 8),
          Expanded(
            child: ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: filteredTools.length,
              separatorBuilder: (_, __) => const SizedBox(height: 12),
              itemBuilder: (context, index) {
                final tool = filteredTools[index];
                return ToolCard(
                  tool: tool,
                  onTap: () {
                    const verifiedToolIds = {
                      'merge-pdf',
                      'split-pdf',
                      'remove-pages',
                      'extract-pages',
                      'organize-pages',
                      'rotate-pdf',
                      'page-numbers',
                      'watermark',
                      'crop-pdf',
                      'jpg-to-pdf',
                      'pdf-to-jpg',
                      'compress-pdf',
                      'scan-to-pdf',
                    };

                    if (verifiedToolIds.contains(tool.id) ||
                        tool.status == ToolStatus.available) {
                      context.push(tool.route);
                    } else {
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(
                              '${tool.displayName} is in development (${tool.status.name}).'),
                          duration: const Duration(seconds: 2),
                        ),
                      );
                    }
                  },
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
