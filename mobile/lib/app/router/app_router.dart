import 'package:go_router/go_router.dart';
import '../../features/home/home_screen.dart';
import '../../features/tools/screens/compress_pdf_screen.dart';
import '../../features/tools/screens/crop_pdf_screen.dart';
import '../../features/tools/screens/edit_pdf_screen.dart';
import '../../features/tools/screens/extract_pages_screen.dart';
import '../../features/tools/screens/jpg_to_pdf_screen.dart';
import '../../features/tools/screens/merge_pdf_screen.dart';
import '../../features/tools/screens/organize_pages_screen.dart';
import '../../features/tools/screens/page_numbers_screen.dart';
import '../../features/tools/screens/pdf_forms_screen.dart';
import '../../features/tools/screens/pdf_to_jpg_screen.dart';
import '../../features/tools/screens/remove_pages_screen.dart';
import '../../features/tools/screens/rotate_pdf_screen.dart';
import '../../features/tools/screens/scan_to_pdf_screen.dart';
import '../../features/tools/screens/sign_pdf_screen.dart';
import '../../features/tools/screens/compare_pdf_screen.dart';
import '../../features/tools/screens/pdf_to_pdfa_screen.dart';
import '../../features/tools/screens/split_pdf_screen.dart';
import '../../features/tools/screens/watermark_screen.dart';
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
    GoRoute(
      path: '/tools/page-numbers',
      builder: (context, state) => const PageNumbersScreen(),
    ),
    GoRoute(
      path: '/tools/watermark',
      builder: (context, state) => const WatermarkScreen(),
    ),
    GoRoute(
      path: '/tools/watermark-pdf',
      builder: (context, state) => const WatermarkScreen(),
    ),
    GoRoute(
      path: '/tools/crop-pdf',
      builder: (context, state) => const CropPdfScreen(),
    ),
    GoRoute(
      path: '/tools/jpg-to-pdf',
      builder: (context, state) => const JpgToPdfScreen(),
    ),
    GoRoute(
      path: '/tools/pdf-to-jpg',
      builder: (context, state) => const PdfToJpgScreen(),
    ),
    GoRoute(
      path: '/tools/compress-pdf',
      builder: (context, state) => const CompressPdfScreen(),
    ),
    GoRoute(
      path: '/tools/scan-to-pdf',
      builder: (context, state) => const ScanToPdfScreen(),
    ),
    GoRoute(
      path: '/tools/edit-pdf',
      builder: (context, state) => const EditPdfScreen(),
    ),
    GoRoute(
      path: '/tools/pdf-forms',
      builder: (context, state) => const PdfFormsScreen(),
    ),
    GoRoute(
      path: '/tools/sign-pdf',
      builder: (context, state) => const SignPdfScreen(),
    ),
    GoRoute(
      path: '/tools/compare-pdf',
      builder: (context, state) => const ComparePdfScreen(),
    ),
    GoRoute(
      path: '/tools/pdf-to-pdfa',
      builder: (context, state) => const PdfToPdfaScreen(),
    ),
  ],
);
