import 'package:material_ui/material_ui.dart';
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
      appBar: AppBar(title: const Text('All tools')),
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
              separatorBuilder: (_, _) => const SizedBox(height: 12),
              itemBuilder: (context, index) {
                final tool = filteredTools[index];
                return ToolCard(
                  tool: tool,
                  onTap: () {
                    if (tool.isReadyForUse) {
                      context.push(tool.route);
                    } else {
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(
                            tool.websiteOnly
                                ? '${tool.displayName} does not work in the app. Use the '
                                      'Startup-PDF website, which uploads your file to a server.'
                                : '${tool.displayName} is not ready yet.',
                          ),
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
