# Tools

Made from `contracts/tool-catalog.json` by `python scripts/validate_catalog.py --write-inventory`. Do not edit.

"Yes" means that tests with real files prove it. `contracts/verified-tools.json` names them.

## organize

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| Merge PDF (`merge-pdf`) | Yes | Yes | Yes | Protected files must be unlocked first. At most 10 files at a time. |
| Split PDF (`split-pdf`) | Yes | Yes | Yes | More than one resulting file is delivered as a ZIP archive. Bookmarks and links to pages that are not in a file are removed from it. |
| Remove Pages (`remove-pages`) | Yes | Yes | Yes | At least one page must remain. Bookmarks and links to deleted pages are removed. |
| Extract Pages (`extract-pages`) | Yes | Yes | Yes | Pages keep the order of the original document. Bookmarks and links to other pages are removed. |
| Organize/Reorder Pages (`organize-pages`) | Yes | Yes | Yes | Enter the new order as page numbers. Every page must appear once. |

## optimize

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| Compress PDF (`compress-pdf`) | Yes | Yes | Yes | Reducing images lowers their quality. If the result is not smaller, you receive the original file. Digital signatures become invalid. |
| Repair PDF (`repair-pdf`) | Yes | Yes | No | Content that is missing from the file cannot be recovered. |

## convert-to-pdf

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| JPG to PDF (`jpg-to-pdf`) | Yes | Yes | Yes | At most 10 images at a time. Transparent areas become white. |
| Word to PDF (`word-to-pdf`) | Yes | Yes | No | Fonts that the server does not have are replaced by similar ones, which can move line breaks. Documents with macros or a password are refused, and linked content from other places is not loaded. |
| PowerPoint to PDF (`powerpoint-to-pdf`) | Yes | Yes | No | Animations, sound and video are not part of the PDF. Fonts that the server does not have are replaced by similar ones. |
| Excel to PDF (`excel-to-pdf`) | Yes | Yes | No | Formulas are calculated again, and links to other files or websites are not loaded. Text that is cut off at the next cell in Excel is also cut off in the PDF. |
| HTML to PDF (`html-to-pdf`) | Yes | Yes | No | Only content inside the file is used. Images, styles and fonts from other addresses are not loaded. Scripts do not run, so parts of a page that scripts create are missing. |

## convert-from-pdf

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| PDF to JPG (`pdf-to-jpg`) | Yes | Yes | Yes | More than one image is delivered as a ZIP archive. The images do not contain text that can be selected. |
| PDF to Word (`pdf-to-word`) | Yes | Yes | No | The layout is approximate. Compare the document with the original. Pages that are images need OCR first. |
| PDF to PowerPoint (`pdf-to-powerpoint`) | Yes | Yes | No | The slides are images, so their text cannot be edited. It is in the notes of each slide. All slides have the size of the first page. |
| PDF to Excel (`pdf-to-excel`) | Yes | Yes | No | Only tables are taken over. A document without tables gives an error. Complicated tables and tables without lines can be divided wrongly. Check the result. |
| PDF to Markdown (`pdf-to-markdown`) | Yes | Yes | In development | Headings are recognized by their size, so some can be missed. Images are left out. Pages that are images need OCR first. |

## edit

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| Rotate PDF (`rotate-pdf`) | Yes | Yes | Yes | Pages turn in steps of 90 degrees. |
| Page Numbers (`page-numbers`) | Yes | Yes | Yes | Numbers are placed on top of the page and can cover existing content at the edge. |
| Watermark (`watermark`) | Yes | Yes | Yes | Only text watermarks are supported. A watermark does not protect a document. It can be removed with other software. |
| Crop PDF (`crop-pdf`) | Yes | Yes | Yes | Cropped content is hidden, not deleted. Use Redact PDF to remove private content. |
| Edit PDF (`edit-pdf`) | Yes | Yes | Yes | New content is placed on top of the page. Existing text does not move. |
| PDF Forms (`pdf-forms`) | Yes | Yes | Yes | XFA forms are not fully supported. |

## security

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| Unlock PDF (`unlock-pdf`) | Yes | Yes | Yes | You must know the password. Unlock only documents that you are allowed to unlock. |
| Protect PDF (`protect-pdf`) | Yes | Yes | In development | A forgotten password cannot be recovered. Permissions depend on the PDF reader. Some readers ignore them. |
| Sign PDF (`sign-pdf`) | Yes | Yes | Yes | A visible signature is only a picture and proves nothing about the document. With a self-signed certificate, the identity of the signer is not verified. |
| Redact PDF (`redact-pdf`) | Yes | Yes | In development | Redacted pages become images, so their text can no longer be selected. The text search cannot see the text in scanned images. Mark the area, or run OCR first. Redaction cannot be undone. Keep your original file. Always check the result before you share it. |
| Compare PDF (`compare-pdf`) | Yes | Yes | Yes | Protected files must be unlocked first. |
| Convert PDF to PDF/A (`pdf-to-pdfa`) | Yes | Yes | In development | Not every PDF can be converted. If the result does not pass the check, you receive an error and no file. |

## scan

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| Scan to PDF (`scan-to-pdf`) | Yes | Yes | Yes | The website uses images that you choose. It does not use your camera. At most 10 images at a time. Recognized text can contain mistakes. |
| OCR PDF (`ocr-pdf`) | Yes | Yes | In development | Recognized text can contain mistakes. Pages that already have text are left as they are. |

## ai

| Tool | Server | Website | Mobile | Limits |
| --- | --- | --- | --- | --- |
| AI Summarizer (`ai-summarizer`) | In development | In development | No | The text of the document is sent to an AI provider, only after you agree. The summary can contain mistakes. Compare it with the document. |
| Translate PDF (`translate-pdf`) | In development | In development | No | The text of the document is sent to an AI provider, only after you agree. The layout and images of the original are not kept, and the translation can contain mistakes. |
