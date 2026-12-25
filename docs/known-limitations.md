# Known limitations

The limits of each tool are in the [tool inventory](product/tool-inventory.md), and the website shows
them before a job starts. This page holds what is not obvious from there.

## Not available

- **AI Summarizer and Translate PDF** are finished but marked as in development, because an
  installation has no key for a provider. They were tried once with a real provider.
- **The mobile app** has 18 tools. The others need programs that do not run on a phone. The app says
  so and does not upload anything.
- **Accounts:** users cannot delete their account or reset a password. There is no e-mail service.

## Conversions

- The results of LibreOffice are close to Microsoft Office, not equal. Missing fonts move lines.
- PDF to Word, Excel and Markdown rebuild a document from text positions. Check the result.
- A chart on top of a table adds empty rows and columns in PDF to Excel.
- Some Tamil text from PDFs made by a browser is read in a slightly wrong order. This affects the notes
  of PDF to PowerPoint and the text for the AI tools.

## Security tools

- Redaction turns whole pages into images. It finds text only where the PDF has a text layer. Always
  look at the result before you share it.
- Digital signatures made without your own certificate are valid, but do not prove who signed. Changing
  a signed document, also with our tools, makes its signature invalid.
- Removing pages also removes bookmarks and links to them.

## Mobile app

- Bookmarks are lost, and form fields become fixed content, when pages are copied into a new file. The
  app says so when it happens.
- Added text that is not Latin is placed as a picture. Answers in forms can only be Latin text.
- A signature is a picture. It is not a digital signature.
- Files up to 100 MB and 500 pages. Results stay in a temporary folder until the next start, so save or
  share them.

## Server

| Limit | Value |
| --- | --- |
| Size of a file | 50 MB |
| Files in a job | 10 |
| Pages in a job | 500 |
| Pixels of an image | 60 million |
| Time of a job | 5 minutes |
| Memory of a job | 2 GB, only enforced on Linux |
| Stored files per user | 500 MB |
| Uploads per minute | 30 |
| Files are kept for | 60 minutes |

- One machine: the database is SQLite and the files are in a local folder.
- Stored files are not encrypted by the application. Use an encrypted disk.
- `CVE-2026-137940` in Pillow has no fixed release. The part it concerns is not used, and a test makes
  sure of that. `scripts/check_advisories.py` fails as soon as a fixed release exists.
