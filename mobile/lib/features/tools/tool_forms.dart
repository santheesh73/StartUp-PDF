import 'package:material_ui/material_ui.dart';

/// The special part of a tool that needs more than simple options.
enum ToolEditor { none, pageOrder, drawing, formFields, signature }

enum ToolInput { pdf, images }

sealed class ToolOption {
  final String key, label;

  const ToolOption(this.key, this.label);
}

class ChoiceOption extends ToolOption {
  final Map<Object, String> choices;

  const ChoiceOption(super.key, super.label, this.choices);
}

class TextOption extends ToolOption {
  final String? help;
  final bool isPassword, isRequired;

  const TextOption(
    super.key,
    super.label, {
    this.help,
    this.isPassword = false,
    this.isRequired = false,
  });
}

class NumberOption extends ToolOption {
  final double min, max;
  final String unit;

  const NumberOption(
    super.key,
    super.label,
    this.min,
    this.max, {
    this.unit = '',
  });
}

class ToggleOption extends ToolOption {
  const ToggleOption(super.key, super.label);
}

/// What the screen of a tool asks for. All tools use the same screen.
class ToolForm {
  final IconData icon;
  final String action;
  final ToolInput input;
  final int minFiles, maxFiles;
  final List<ToolOption> options;
  final Map<String, Object?> defaults;
  final ToolEditor editor;

  /// What the user should know before the start.
  final String? limitation;

  const ToolForm({
    required this.icon,
    required this.action,
    this.input = ToolInput.pdf,
    this.minFiles = 1,
    this.maxFiles = 1,
    this.options = const [],
    this.defaults = const {},
    this.editor = ToolEditor.none,
    this.limitation,
  });
}

const _pages = TextOption(
  'pages',
  'Pages',
  help: 'For example: all, odd, 1-3, 5',
);
const _copiesPages =
    'Bookmarks are not part of the result, and form fields become ordinary text.';

const Map<String, ToolForm> toolForms = {
  'merge-pdf': ToolForm(
    icon: Icons.call_merge,
    action: 'Merge files',
    minFiles: 2,
    maxFiles: 50,
    limitation: _copiesPages,
  ),
  'split-pdf': ToolForm(
    icon: Icons.content_cut,
    action: 'Split file',
    options: [
      TextOption(
        'ranges',
        'New files',
        help: 'For example: 1-3; 4-6. Leave empty for one file per page.',
      ),
    ],
    limitation: _copiesPages,
  ),
  'remove-pages': ToolForm(
    icon: Icons.delete_sweep,
    action: 'Remove pages',
    options: [
      TextOption(
        'pages',
        'Pages to remove',
        help: 'For example: 2, 5-7',
        isRequired: true,
      ),
    ],
    limitation: _copiesPages,
  ),
  'extract-pages': ToolForm(
    icon: Icons.copy,
    action: 'Extract pages',
    options: [
      TextOption(
        'pages',
        'Pages to keep',
        help: 'For example: 2, 5-7',
        isRequired: true,
      ),
      ToggleOption('separate', 'Make one file per page'),
    ],
    limitation: _copiesPages,
  ),
  'organize-pages': ToolForm(
    icon: Icons.grid_view,
    action: 'Save new order',
    editor: ToolEditor.pageOrder,
    limitation: _copiesPages,
  ),
  'rotate-pdf': ToolForm(
    icon: Icons.rotate_right,
    action: 'Rotate pages',
    options: [
      ChoiceOption('angle', 'Turn clockwise', {
        90: '90°',
        180: '180°',
        270: '270°',
      }),
      _pages,
    ],
    defaults: {'angle': 90, 'pages': 'all'},
  ),
  'page-numbers': ToolForm(
    icon: Icons.format_list_numbered,
    action: 'Add page numbers',
    options: [
      ChoiceOption('position', 'Position', {
        'bottom-left': 'Bottom left',
        'bottom-center': 'Bottom center',
        'bottom-right': 'Bottom right',
        'top-left': 'Top left',
        'top-center': 'Top center',
        'top-right': 'Top right',
      }),
      ChoiceOption('format', 'Style', {
        '{n}': '1',
        'Page {n}': 'Page 1',
        'Page {n} of {total}': 'Page 1 of 9',
      }),
      NumberOption('start', 'First number', 1, 100),
      NumberOption('fontSize', 'Text size', 6, 36, unit: ' pt'),
      _pages,
    ],
    defaults: {
      'position': 'bottom-center',
      'format': '{n}',
      'start': 1,
      'fontSize': 11,
      'pages': 'all',
    },
  ),
  'watermark': ToolForm(
    icon: Icons.branding_watermark,
    action: 'Add watermark',
    options: [
      TextOption('text', 'Text', isRequired: true),
      ChoiceOption('position', 'Position', {
        'top': 'Top',
        'center': 'Center',
        'bottom': 'Bottom',
      }),
      NumberOption('fontSize', 'Text size', 12, 144, unit: ' pt'),
      NumberOption('angle', 'Angle', -90, 90, unit: '°'),
      NumberOption('opacity', 'Strength', 10, 100, unit: '%'),
      _pages,
    ],
    defaults: {
      'position': 'center',
      'fontSize': 48,
      'angle': 45,
      'opacity': 30,
      'pages': 'all',
    },
  ),
  'crop-pdf': ToolForm(
    icon: Icons.crop,
    action: 'Crop pages',
    options: [
      NumberOption('top', 'Cut from the top', 0, 300, unit: ' pt'),
      NumberOption('bottom', 'Cut from the bottom', 0, 300, unit: ' pt'),
      NumberOption('left', 'Cut from the left', 0, 300, unit: ' pt'),
      NumberOption('right', 'Cut from the right', 0, 300, unit: ' pt'),
      _pages,
    ],
    defaults: {
      'top': 36,
      'bottom': 36,
      'left': 36,
      'right': 36,
      'pages': 'all',
    },
    limitation:
        'Cropping hides the margins. It does not delete what is there. '
        '72 pt are 2.5 cm.',
  ),
  'jpg-to-pdf': ToolForm(
    icon: Icons.image,
    action: 'Create PDF',
    input: ToolInput.images,
    maxFiles: 100,
    options: _pageLayout,
    defaults: {'pageSize': 'a4', 'orientation': 'auto', 'margin': 0},
  ),
  'scan-to-pdf': ToolForm(
    icon: Icons.document_scanner,
    action: 'Create PDF',
    input: ToolInput.images,
    maxFiles: 100,
    options: _pageLayout,
    defaults: {'pageSize': 'a4', 'orientation': 'auto', 'margin': 0},
    limitation:
        'The result contains pictures. Use OCR on the website if the text '
        'must be searchable.',
  ),
  'pdf-to-jpg': ToolForm(
    icon: Icons.photo_library,
    action: 'Create pictures',
    options: [
      ChoiceOption('dpi', 'Sharpness', {
        72: 'Screen (72 dpi)',
        150: 'Normal (150 dpi)',
        300: 'Print (300 dpi)',
      }),
      NumberOption('quality', 'JPG quality', 40, 100, unit: '%'),
      _pages,
    ],
    defaults: {'dpi': 150, 'quality': 90, 'pages': 'all'},
  ),
  'compress-pdf': ToolForm(
    icon: Icons.compress,
    action: 'Compress file',
    options: [
      ChoiceOption('level', 'Compression', {
        'light': 'Light: best quality',
        'balanced': 'Balanced',
        'strong': 'Strong: smallest file',
      }),
    ],
    defaults: {'level': 'balanced'},
    limitation: 'Mostly helps files with photos. Text always stays sharp.',
  ),
  'edit-pdf': ToolForm(
    icon: Icons.edit,
    action: 'Save changes',
    editor: ToolEditor.drawing,
    limitation: 'You can add to a page, but not change the text that is there.',
  ),
  'pdf-forms': ToolForm(
    icon: Icons.checklist,
    action: 'Save form',
    options: [
      ToggleOption('flatten', 'Nobody can change the answers afterwards'),
    ],
    editor: ToolEditor.formFields,
    limitation: 'In the app, answers can only have Latin letters.',
  ),
  'unlock-pdf': ToolForm(
    icon: Icons.lock_open,
    action: 'Remove password',
    options: [
      TextOption(
        'password',
        'Password of the file',
        isPassword: true,
        isRequired: true,
      ),
    ],
    limitation: 'Only unlock files that you are allowed to unlock.',
  ),
  'sign-pdf': ToolForm(
    icon: Icons.draw,
    action: 'Add signature',
    options: [
      ChoiceOption('position', 'Position', {
        'bottom-left': 'Bottom left',
        'bottom-center': 'Bottom center',
        'bottom-right': 'Bottom right',
        'top-left': 'Top left',
        'top-center': 'Top center',
        'top-right': 'Top right',
      }),
      NumberOption('size', 'Width', 10, 90, unit: '% of the page'),
      _pages,
    ],
    defaults: {'position': 'bottom-right', 'size': 30, 'pages': '1'},
    editor: ToolEditor.signature,
    limitation:
        'This adds a picture of your signature. For a digital signature with '
        'a certificate, use the website.',
  ),
  'compare-pdf': ToolForm(
    icon: Icons.compare,
    action: 'Compare files',
    minFiles: 2,
    maxFiles: 2,
  ),
};

const _pageLayout = [
  ChoiceOption('pageSize', 'Page size', {
    'a4': 'A4',
    'letter': 'Letter',
    'fit': 'Same as the picture',
  }),
  ChoiceOption('orientation', 'Direction', {
    'auto': 'Automatic',
    'portrait': 'Upright',
    'landscape': 'Sideways',
  }),
  NumberOption('margin', 'Margin', 0, 72, unit: ' pt'),
];
