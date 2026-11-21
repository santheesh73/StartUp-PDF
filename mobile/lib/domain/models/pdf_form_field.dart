enum PdfFormFieldType {
  text,
  checkbox,
  radio,
  dropdown,
  list,
  signature,
}

class PdfFormFieldModel {
  final String name;
  final PdfFormFieldType type;
  final dynamic value;
  final dynamic defaultValue;
  final bool readOnly;
  final bool required;
  final bool multiline;
  final List<String> options;
  final int? page;
  final List<double>? rect; // [x1, y1, x2, y2]
  final int objectId;
  final String onState;

  const PdfFormFieldModel({
    required this.name,
    required this.type,
    this.value,
    this.defaultValue,
    this.readOnly = false,
    this.required = false,
    this.multiline = false,
    this.options = const [],
    this.page,
    this.rect,
    required this.objectId,
    this.onState = 'Yes',
  });

  PdfFormFieldModel copyWith({
    dynamic value,
  }) {
    return PdfFormFieldModel(
      name: name,
      type: type,
      value: value,
      defaultValue: defaultValue,
      readOnly: readOnly,
      required: required,
      multiline: multiline,
      options: options,
      page: page,
      rect: rect,
      objectId: objectId,
      onState: onState,
    );
  }

  Map<String, dynamic> toJson() => {
        'name': name,
        'type': type.name,
        'value': value,
        'defaultValue': defaultValue,
        'readOnly': readOnly,
        'required': required,
        'multiline': multiline,
        'options': options,
        'page': page,
        'rect': rect,
        'objectId': objectId,
      };
}
