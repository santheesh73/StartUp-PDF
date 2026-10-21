import 'package:go_router/go_router.dart';
import '../../features/home/home_screen.dart';
import '../../features/tools/screens/extract_pages_screen.dart';
import '../../features/tools/screens/merge_pdf_screen.dart';
import '../../features/tools/screens/organize_pages_screen.dart';
import '../../features/tools/screens/remove_pages_screen.dart';
import '../../features/tools/screens/rotate_pdf_screen.dart';
import '../../features/tools/screens/split_pdf_screen.dart';
import '../../features/tools/tool_catalog_screen.dart';
import '../../features/viewer/document_viewer_screen.dart';

final GoRouter appRouter = GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(
      path: '/',
      builder: (context, state) => const HomeScreen(),
    ),
    GoRoute(
      path: '/tools',
      builder: (context, state) => const ToolCatalogScreen(),
    ),
    GoRoute(
      path: '/viewer',
      builder: (context, state) {
        final path = state.uri.queryParameters['path'];
        return DocumentViewerScreen(initialFilePath: path);
      },
    ),
    GoRoute(
      path: '/tools/merge-pdf',
      builder: (context, state) => const MergePdfScreen(),
    ),
    GoRoute(
      path: '/tools/split-pdf',
      builder: (context, state) => const SplitPdfScreen(),
    ),
    GoRoute(
      path: '/tools/remove-pages',
      builder: (context, state) => const RemovePagesScreen(),
    ),
    GoRoute(
      path: '/tools/extract-pages',
      builder: (context, state) => const ExtractPagesScreen(),
    ),
    GoRoute(
      path: '/tools/organize-pages',
      builder: (context, state) => const OrganizePagesScreen(),
    ),
    GoRoute(
      path: '/tools/rotate-pdf',
      builder: (context, state) => const RotatePdfScreen(),
    ),
  ],
);
