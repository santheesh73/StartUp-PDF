import 'package:flutter/material.dart';
import '../../data/local/tool_catalog_data.dart';
import '../../domain/models/tool.dart';

class ToolCatalogScreen extends StatelessWidget {
  const ToolCatalogScreen({super.key});

  static const List<PdfTool> tools = ToolCatalogData.allTools;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Tool Catalog (33 Planned)'),
      ),
      body: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: tools.length,
        separatorBuilder: (_, __) => const SizedBox(height: 12),
        itemBuilder: (context, index) {
          final tool = tools[index];
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        tool.displayName,
                        style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                      ),
                      Chip(
                        label: Text(
                          tool.status.name,
                          style: const TextStyle(fontSize: 12),
                        ),
                        backgroundColor: Colors.amber.shade100,
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(tool.description),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      const Icon(Icons.offline_pin_outlined, size: 16, color: Colors.green),
                      const SizedBox(width: 4),
                      Text(
                        'Mobile Feasibility: ${tool.mobileFeasibility.name}',
                        style: const TextStyle(fontSize: 12, color: Colors.black54),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
