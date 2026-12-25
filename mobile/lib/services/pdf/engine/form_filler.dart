import 'dart:ffi';

import 'package:ffi/ffi.dart';
import 'package:pdfium_flutter/pdfium_flutter.dart';

import 'pdfium_document.dart';
import 'tool_error.dart';

enum FormFieldKind { text, checkbox, radio, dropdown, list }

/// A form field that the user can fill in.
class FormFieldInfo {
  final String name;
  final FormFieldKind kind;

  /// A text, or `true` and `false` for a checkbox.
  final Object value;
  final List<String> options;
  final int page;

  const FormFieldInfo(
    this.name,
    this.kind,
    this.value,
    this.options,
    this.page,
  );
}

const _kinds = {
  FPDF_FORMFIELD_TEXTFIELD: FormFieldKind.text,
  FPDF_FORMFIELD_CHECKBOX: FormFieldKind.checkbox,
  FPDF_FORMFIELD_RADIOBUTTON: FormFieldKind.radio,
  FPDF_FORMFIELD_COMBOBOX: FormFieldKind.dropdown,
  FPDF_FORMFIELD_LISTBOX: FormFieldKind.list,
};

String _string(int Function(Pointer<UnsignedShort> buffer, int length) read) {
  final length = read(nullptr, 0);
  if (length <= 2) return '';
  return using((arena) {
    final buffer = arena<Uint16>(length ~/ 2);
    read(buffer.cast(), length);
    return String.fromCharCodes(buffer.asTypedList(length ~/ 2 - 1));
  });
}

void _eachWidget(
  PdfiumDocument document,
  void Function(int index, FPDF_PAGE page, FPDF_ANNOTATION widget) action,
) {
  final form = document.form;
  for (var i = 0; i < document.pageCount; i++) {
    document.withPage(i, (page) {
      pdfium.FORM_OnAfterLoadPage(page, form);
      for (var n = 0; n < pdfium.FPDFPage_GetAnnotCount(page); n++) {
        final annotation = pdfium.FPDFPage_GetAnnot(page, n);
        if (annotation == nullptr) continue;
        if (pdfium.FPDFAnnot_GetSubtype(annotation) == FPDF_ANNOT_WIDGET) {
          action(i, page, annotation);
        }
        pdfium.FPDFPage_CloseAnnot(annotation);
      }
      pdfium.FORM_ForceToKillFocus(form);
      pdfium.FORM_OnBeforeClosePage(page, form);
    });
  }
}

String _name(PdfiumDocument d, FPDF_ANNOTATION a) => _string(
  (buffer, length) =>
      pdfium.FPDFAnnot_GetFormFieldName(d.form, a, buffer.cast(), length),
);

String _value(PdfiumDocument d, FPDF_ANNOTATION a) => _string(
  (buffer, length) =>
      pdfium.FPDFAnnot_GetFormFieldValue(d.form, a, buffer.cast(), length),
);

String _export(PdfiumDocument d, FPDF_ANNOTATION a) => _string(
  (buffer, length) => pdfium.FPDFAnnot_GetFormFieldExportValue(
    d.form,
    a,
    buffer.cast(),
    length,
  ),
);

List<String> _options(PdfiumDocument d, FPDF_ANNOTATION a) => [
  for (var i = 0; i < pdfium.FPDFAnnot_GetOptionCount(d.form, a); i++)
    _string(
      (buffer, length) =>
          pdfium.FPDFAnnot_GetOptionLabel(d.form, a, i, buffer.cast(), length),
    ),
];

bool _isReadOnly(PdfiumDocument d, FPDF_ANNOTATION a) =>
    pdfium.FPDFAnnot_GetFormFieldFlags(d.form, a) & 1 != 0;

List<FormFieldInfo> readForm(PdfiumDocument document) {
  final fields = <String, FormFieldInfo>{};
  _eachWidget(document, (index, page, widget) {
    final kind =
        _kinds[pdfium.FPDFAnnot_GetFormFieldType(document.form, widget)];
    if (kind == null || _isReadOnly(document, widget)) return;
    final name = _name(document, widget);
    final isOn = pdfium.FPDFAnnot_IsChecked(document.form, widget) != 0;
    if (kind == FormFieldKind.radio) {
      final known = fields[name];
      final export = _export(document, widget);
      fields[name] = FormFieldInfo(
        name,
        kind,
        isOn ? export : known?.value ?? '',
        [...?known?.options, export],
        known?.page ?? index,
      );
    } else if (!fields.containsKey(name)) {
      fields[name] = FormFieldInfo(
        name,
        kind,
        kind == FormFieldKind.checkbox ? isOn : _value(document, widget),
        kind == FormFieldKind.dropdown || kind == FormFieldKind.list
            ? _options(document, widget)
            : const [],
        index,
      );
    }
  });
  return fields.values.toList();
}

/// Fill in fields like a user would, so that their look is updated as well.
void fillForm(PdfiumDocument document, Map<String, Object?> values) {
  final form = document.form;
  final open = {...values.keys};
  _eachWidget(document, (_, page, widget) {
    final name = _name(document, widget);
    if (!open.contains(name)) return;
    if (_isReadOnly(document, widget)) {
      throw ToolError(
        'INVALID_PARAMETERS',
        'The field "$name" cannot be changed.',
      );
    }
    final value = values[name];
    final kind = _kinds[pdfium.FPDFAnnot_GetFormFieldType(form, widget)];
    switch (kind) {
      case FormFieldKind.text:
        final text = '$value';
        if (text.codeUnits.any(
          (unit) => unit > 255 || unit < 32 && unit != 10,
        )) {
          throw ToolError(
            'UNSUPPORTED_TEXT',
            'The app can only write Latin letters into the field "$name". '
                'Use the website for other scripts.',
          );
        }
        pdfium.FORM_SetFocusedAnnot(form, widget);
        pdfium.FORM_SelectAllText(form, page);
        using(
          (arena) => pdfium.FORM_ReplaceSelection(
            form,
            page,
            text.toNativeUtf16(allocator: arena).cast(),
          ),
        );
        pdfium.FORM_ForceToKillFocus(form);
        open.remove(name);
      case FormFieldKind.dropdown || FormFieldKind.list:
        final index = _options(document, widget).indexOf('$value');
        if (index < 0) {
          throw ToolError(
            'INVALID_PARAMETERS',
            'Choose an option for "$name".',
          );
        }
        pdfium.FORM_SetFocusedAnnot(form, widget);
        pdfium.FORM_SetIndexSelected(form, page, index, 1);
        pdfium.FORM_ForceToKillFocus(form);
        open.remove(name);
      case FormFieldKind.checkbox:
        final isOn = pdfium.FPDFAnnot_IsChecked(form, widget) != 0;
        if (isOn != (value == true)) _press(document, page, widget);
        open.remove(name);
      case FormFieldKind.radio:
        if (_export(document, widget) != '$value') return;
        if (pdfium.FPDFAnnot_IsChecked(form, widget) == 0) {
          _press(document, page, widget);
        }
        open.remove(name);
      case null:
        return;
    }
  });
  if (open.isNotEmpty) {
    throw ToolError('INVALID_PARAMETERS', 'There is no field "${open.first}".');
  }
  final now = {for (final field in readForm(document)) field.name: field.value};
  for (final MapEntry(:key, :value) in values.entries) {
    if ('${now[key]}'.replaceAll('\r', '\n') != '$value') {
      throw ToolError(
        'PROCESSING_FAILED',
        'The field "$key" does not accept this value.',
      );
    }
  }
}

void _press(PdfiumDocument document, FPDF_PAGE page, FPDF_ANNOTATION widget) =>
    using((arena) {
      final rect = arena<FS_RECTF>();
      pdfium.FPDFAnnot_GetRect(widget, rect);
      final x = (rect.ref.left + rect.ref.right) / 2;
      final y = (rect.ref.bottom + rect.ref.top) / 2;
      pdfium.FORM_OnLButtonDown(document.form, page, 0, x, y);
      pdfium.FORM_OnLButtonUp(document.form, page, 0, x, y);
    });
