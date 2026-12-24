"""PDF engine built on pikepdf (structure) and pypdfium2 (rendering and text)."""

import logging

# These libraries write names and document text to their logs
for _name in ("pyhanko", "pyhanko_certvalidator", "pdfminer", "pikepdf", "fontTools"):
    logging.getLogger(_name).disabled = True
    logging.getLogger(_name).setLevel(logging.CRITICAL + 1)
