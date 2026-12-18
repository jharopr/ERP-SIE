"""Uso: python generar_pdf.py [documento.md o documento.lmd]

Requiere Python, Chrome o Edge y las bibliotecas de requirements-pdf.txt.
Cada línea horizontal de Markdown (---) inicia una nueva página.
"""
import argparse
import re
from html import escape
from pathlib import Path

import markdown
from playwright.sync_api import Error, sync_playwright


CSS = """
@page { size: A4; margin: 23mm 19mm 21mm; }
body { margin: 0; color: #24394d; font: 11.4pt/1.45 'Segoe UI', sans-serif; }
h1,h2,h3 { break-after: avoid; color: #12334e; line-height: 1.14; }
h1,h2 { font-size: 25pt; letter-spacing: -.65pt; margin: 0 0 15pt; }
h3 { font-size: 14pt; margin: 18pt 0 7pt; color: #006e68; }
p,ol,ul { margin: 0 0 9pt; orphans: 2; widows: 2; }
ul,ol { padding-left: 19pt; }
li { margin-bottom: 5pt; }
li::marker { color:#00756c; font-weight: bold; }
strong { color: #143852; }
blockquote { margin: 15pt 0 0; padding: 11pt 14pt; background: #e6f5f2;
  border-left: 3pt solid #00796d; break-inside: avoid; }
blockquote p:last-child { margin-bottom: 0; }
hr { border: 0; margin: 0; height: 0; break-after: page; }
table { border-collapse: collapse; width: 100%; font-size: 10.3pt; line-height: 1.32;
  margin: 8pt 0 12pt; font-variant-numeric: tabular-nums; }
th,td { text-align: left; padding: 6.5pt 7pt; vertical-align: top; }
table:has(th:nth-child(5)) :is(th, td) { padding: 4.5pt 6pt; }
th { color: white; background: #163e59; font-weight: 600; }
td { border-bottom: .6pt solid #cfdee5; }
tbody tr:nth-child(even) { background: #f1f6f8; }
tr { break-inside: avoid; }
img { max-width:100%; }
pre { white-space:pre-wrap; }
"""


def band(left, right, top):
    edge = "bottom" if top else "top"
    return f"""<div style="width:100%;margin:0 19mm;font:600 9px 'Segoe UI',sans-serif;
        letter-spacing:1px;color:#146965;display:flex;justify-content:space-between;
        border-{edge}:1px solid #bad3d7;padding:7px 0"><span>{left}</span><span>{right}</span></div>"""


def generate(source):
    body = markdown.markdown(source.read_text(encoding="utf-8-sig"),
                             extensions=["tables", "fenced_code", "sane_lists"])
    # Montos sin cortes de línea: "S/ 5 741,22" y "2 960 km" no se parten entre dos renglones.
    body = re.sub(r"(S/|US\$) (?=\d)", "\\1&nbsp;", body)
    body = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "&nbsp;", body)
    output = source.with_suffix(".pdf")
    html = f"""<!doctype html><html lang="es"><meta charset="utf-8">
    <title>{escape(source.stem.replace('_', ' ').title())}</title>
    <base href="{escape(source.parent.as_uri())}/"><style>{CSS}</style><body>{body}</body></html>"""
    with sync_playwright() as pw:
        for channel in ("chrome", "msedge", None):
            try:
                browser = pw.chromium.launch(channel=channel)
                break
            except Error:
                if channel is None:
                    raise
        try:
            page = browser.new_page(java_script_enabled=False)
            page.set_content(html)
            page.pdf(path=output, prefer_css_page_size=True, print_background=True,
                     display_header_footer=True,
                     header_template=band("IMPORTACIONES MYS HERMANOS S.A.C.", "UNI  /  FIIS     ·     GE703", True),
                     footer_template=band("SISTEMAS INTEGRADOS EMPRESARIALES    /    GRUPO 7",
                                          '<span class="pageNumber"></span> / <span class="totalPages"></span>', False))
        finally:
            browser.close()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path, nargs="?",
                        default=Path(__file__).with_name("PROBLEMA_DE_NEGOCIO.md"))
    args = parser.parse_args()
    if args.archivo.suffix.lower() not in (".md", ".lmd") or not args.archivo.is_file():
        parser.error("Indica un archivo Markdown existente (.md o .lmd).")
    print(generate(args.archivo.resolve()))
