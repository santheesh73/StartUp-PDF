import 'package:go_router/go_router.dart';
import '../../features/home/home_screen.dart';
import '../../features/tools/tool_catalog_screen.dart';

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
  ],
);
