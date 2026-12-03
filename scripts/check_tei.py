"""Revisa la estructura de los TEI de GROBID y la compara contra el texto del PDF.

No es parte del pipeline: es un diagnóstico para correr después de (re)generar los TEI
con scripts/grobid_batch.sh, y antes de confiar en lo que sale del convertidor.

Uso:
    uv run python scripts/check_tei.py            # estructura + comparación con el PDF
    uv run python scripts/check_tei.py --no-pdf   # solo estructura (no necesita pdftotext)

La comparación con el PDF usa `pdftotext` (paquete poppler-utils) y es una heurística:
busca oraciones de prosa del PDF que no aparecen en ninguna parte del TEI. Da falsos
positivos en PDFs con texto encimado (pdftotext sale revuelto) y no mide filas de tablas.
"""

import argparse
import collections
import re
import subprocess
import tempfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
TEI_DIR = ROOT / "data" / "raw" / "tei"
PDF_DIR = ROOT / "data" / "raw" / "pdf"

NS = {"t": "http://www.tei-c.org/ns/1.0"}
T = "{%s}" % NS["t"]
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

# Hijos que el convertidor sabe manejar. Cualquier otro se reporta (p. ej., si cambia la versión de GROBID).
EXPECTED_CHILDREN = {
    "body": {"div", "figure", "note"},
    "div": {"head", "p", "formula", "note"},
    "p": {"ref"},
}
SHORT_ABSTRACT = 100  # palabras
MIN_DUP_WORDS = 15  # párrafos más cortos que esto pueden repetirse legítimamente


def localname(el):
    return etree.QName(el).localname


def text_of(el):
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def words(s):
    return len(s.split())


def check_structure(pid, root):
    """Devuelve (lista de avisos, contador de rutas de elementos)."""
    warn = []
    header = root.find("t:teiHeader", NS)
    body = root.find("t:text/t:body", NS)

    # Header
    if not text_of(header.find(".//t:titleStmt/t:title", NS)):
        warn.append("título vacío")
    if not header.findall(".//t:sourceDesc//t:author/t:persName", NS):
        warn.append("sin autores en sourceDesc")
    abstract = header.find(".//t:profileDesc/t:abstract", NS)
    ab_words = words(text_of(abstract))
    if ab_words == 0:
        warn.append("abstract vacío (¿quedó en una figura o en el body?)")
    elif ab_words < SHORT_ABSTRACT:
        warn.append(f"abstract corto: {ab_words} palabras")
    if abstract is not None and len(abstract.findall("t:div", NS)) > 1:
        warn.append(f"abstract con {len(abstract.findall('t:div', NS))} divs")

    # Hijos inesperados en body, div y p (abstract incluido)
    containers = [("body", body)]
    containers += [("div", d) for d in body.findall("t:div", NS)]
    containers += [("p", p) for p in body.findall("t:div/t:p", NS)]
    if abstract is not None:
        containers += [("p", p) for p in abstract.iter(T + "p")]
    unexpected = collections.Counter(
        f"{kind}/{localname(child)}"
        for kind, el in containers
        for child in el
        if not isinstance(child.tag, str) or localname(child) not in EXPECTED_CHILDREN[kind]
    )
    if unexpected:
        warn.append(f"hijos inesperados: {dict(unexpected)}")

    # Secciones
    divs = body.findall("t:div", NS)
    nested = [d for d in body.iter(T + "div") if d.getparent() is not body]
    if nested:
        warn.append(f"{len(nested)} divs anidados")
    heads = [d.find("t:head", NS) for d in divs]
    no_head = sum(h is None for h in heads)
    if no_head:
        warn.append(f"{no_head} secciones sin <head>")
    if not any(h is not None and h.get("n") for h in heads):
        warn.append("ninguna sección trae n")

    # Figuras y tablas
    figures = root.findall(".//t:text//t:figure", NS)
    outside = [f.get(XML_ID) for f in figures if f.getparent() is not body]
    if outside:
        warn.append(f"figuras/tablas fuera de <body>: {outside}")
    empty = [f.get(XML_ID) for f in figures if f.get("type") == "table" and not any(text_of(c) for c in f.iter(T + "cell"))]
    if empty:
        warn.append(f"tablas sin celdas: {empty}")
    other_types = {f.get("type") for f in figures} - {None, "table"}
    if other_types:
        warn.append(f"figure con type desconocido: {other_types}")

    # Referencias
    ids = {el.get(XML_ID) for el in root.iter() if isinstance(el.tag, str) and el.get(XML_ID)}
    refs = list(body.iter(T + "ref")) + (list(abstract.iter(T + "ref")) if abstract is not None else [])
    dangling = [r.get("target") for r in refs if r.get("target") and r.get("type") != "url" and r.get("target").lstrip("#") not in ids]
    if dangling:
        warn.append(f"target sin destino: {dangling[:5]}")
    multi = [r.get("target") for r in refs if r.get("target") and " " in r.get("target").strip()]
    if multi:
        warn.append(f"target con varios ids: {multi[:3]}")

    # Párrafos duplicados
    paragraphs = [text_of(p) for p in body.findall("t:div/t:p", NS)]
    counts = collections.Counter(p for p in paragraphs if words(p) >= MIN_DUP_WORDS)
    dups = sum(n - 1 for n in counts.values() if n > 1)
    if dups:
        warn.append(f"{dups} párrafos duplicados")

    # Caracteres raros
    full = "".join(root.find("t:text", NS).itertext()) + text_of(abstract)
    for name, ch in {"reemplazo �": "�", "ancho cero": "​", "ligadura ﬁ": "ﬁ", "ligadura ﬂ": "ﬂ"}.items():
        if full.count(ch):
            warn.append(f"{full.count(ch)} caracteres '{name}'")

    # Rutas de elementos dentro del abstract y el body, para el resumen global
    paths = collections.Counter()
    for top in [abstract, body]:
        if top is None:
            continue
        for el in top.iterdescendants():
            if isinstance(el.tag, str):
                chain = [localname(a) for a in el.iterancestors() if a is not top][::-1]
                chain = [c for c in chain if c not in ("TEI", "text", "teiHeader", "profileDesc")]
                paths["/".join([localname(top)] + chain + [localname(el)])] += 1
    return warn, paths


def normalize(s):
    s = s.lower().replace("ﬁ", "fi").replace("ﬂ", "fl").replace("­", "").replace("​", "")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# Oraciones del PDF que no cuentan como contenido perdido: bibliografía, licencias, encabezados editoriales.
BOILERPLATE = re.compile(
    r"\bet al\b|\b(19|20)\d\d\b.*\b(19|20)\d\d\b|doi|copyright|license|licensee|creative commons"
    r"|received|accepted|published|citation|correspondence|edited by|reviewed by"
)


def missing_sentences(root, pdf_text):
    """Oraciones de prosa del PDF que no aparecen en ninguna parte del TEI."""
    tei = " " + normalize("".join(root.itertext())) + " "
    missing = []
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(pdf_text.split())):
        w = normalize(sentence).split()
        if len(w) < 14 or sum(x.isalpha() and len(x) > 2 for x in w) / len(w) < 0.75:
            continue  # muy corta, o es una tabla / fórmula
        if BOILERPLATE.search(sentence.lower()):
            continue
        windows = [" ".join(w[i : i + 6]) for i in range(0, len(w) - 5, 3)]
        found = sum(f" {x} " in tei for x in windows) / len(windows)
        if found < 0.34:
            missing.append(sentence)
    return missing


def pdf_to_text(pdf, out_dir):
    out = out_dir / f"{pdf.stem}.txt"
    subprocess.run(["pdftotext", "-q", str(pdf), str(out)], check=True)
    return out.read_text(errors="replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-pdf", action="store_true", help="no comparar contra el texto del PDF")
    parser.add_argument("--show", type=int, default=3, help="oraciones perdidas a mostrar por paper")
    args = parser.parse_args()

    tei_files = sorted(TEI_DIR.glob("*.tei.xml"))
    if not tei_files:
        raise SystemExit(f"No hay TEI en {TEI_DIR}. Corre scripts/grobid_batch.sh primero.")

    all_paths = collections.Counter()
    papers_per_path = collections.Counter()
    report = {}
    with tempfile.TemporaryDirectory() as tmp:
        for tei_path in tei_files:
            pid = tei_path.name.removesuffix(".tei.xml")
            try:
                root = etree.parse(str(tei_path)).getroot()
            except etree.XMLSyntaxError as e:
                report[pid] = ([f"NO SE PUEDE PARSEAR: {e}"], [])
                continue
            warn, paths = check_structure(pid, root)
            all_paths.update(paths)
            papers_per_path.update(paths.keys())
            lost = []
            pdf = PDF_DIR / f"{pid}.pdf"
            if not args.no_pdf and pdf.exists():
                lost = missing_sentences(root, pdf_to_text(pdf, Path(tmp)))
            report[pid] = (warn, lost)

    print(f"== Estructura de abstract y body en {len(tei_files)} TEI (ocurrencias, papers)\n")
    for path in sorted(all_paths):
        print(f"  {path:45} {all_paths[path]:6} {papers_per_path[path]:4}")

    print("\n== Avisos por paper\n")
    for pid, (warn, lost) in report.items():
        if lost:
            warn = warn + [f"{len(lost)} oraciones del PDF no están en el TEI"]
        if not warn:
            continue
        print(pid)
        for w in warn:
            print(f"  - {w}")
        for s in lost[: args.show]:
            print(f"      · {s[:110]}")
    clean = sum(1 for warn, lost in report.values() if not warn and not lost)
    print(f"\n{clean} de {len(report)} papers sin avisos.")


if __name__ == "__main__":
    main()
