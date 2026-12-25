import 'package:go_router/go_router.dart';

import '../../data/local/tool_catalog_data.dart';
import '../../features/home/home_screen.dart';
import '../../features/tools/tool_catalog_screen.dart';
import '../../features/tools/tool_screen.dart';
import '../../features/viewer/document_viewer_screen.dart';

GoRouter createRouter() => GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(path: '/', builder: (context, state) => const HomeScreen()),
    GoRoute(
      path: '/tools',
      builder: (context, state) => const ToolCatalogScreen(),
    ),
    GoRoute(
      path: '/viewer',
      builder: (context, state) => DocumentViewerScreen(
        key: state.pageKey,
        path: state.uri.queryParameters['path'],
      ),
    ),
    for (final tool in ToolCatalogData.allTools)
      if (tool.isReadyForUse)
        GoRoute(
          path: tool.route,
          builder: (context, state) => ToolScreen(tool: tool),
        ),
  ],
);
