"""Pruebas del convertidor TEI → esquema (src/myorag/tei.py)."""

from pathlib import Path

import pytest
from lxml import etree

from myorag.tei import NS, parse_paragraph

TEI_DIR = Path(__file__).parent.parent / "data" / "raw" / "tei"
TEI_FILES = sorted(TEI_DIR.glob("*.tei.xml"))


def make_p(inner: str):
    """Construye un <p> de TEI a partir de su contenido, para no depender de un archivo."""
    return etree.fromstring(f'<p xmlns="{NS["t"]}">{inner}</p>')


def ref_texts(paragraph):
    """Lo que hay en el texto en la posición de cada referencia."""
    return [paragraph.text[r.start : r.end] for r in paragraph.references]


# ---------- casos chicos, escritos a mano ----------


def test_paragraph_without_references():
    p = parse_paragraph(make_p("Plain text."))
    assert p.text == "Plain text."
    assert p.references == []


def test_reference_position_and_fields():
    p = parse_paragraph(make_p('Shown in <ref type="bibr" target="#b11">[12]</ref>.'))
    assert p.text == "Shown in [12]."
    assert ref_texts(p) == ["[12]"]
    [r] = p.references
    assert r.target_reference == "b11"  # sin el "#"
    assert r.type == "bibr"


def test_consecutive_references_without_text_between():
    # Caso real de jaramillo2020: "[52, 53]" partido en dos <ref> pegados (el tail del primero es None).
    p = parse_paragraph(
        make_p(
            'proposed in <ref type="bibr" target="#b51">[52,</ref>'
            '<ref type="bibr" target="#b52">53]</ref>, which'
        )
    )
    assert p.text == "proposed in [52,53], which"
    assert ref_texts(p) == ["[52,", "53]"]


def test_table_reference_keeps_only_the_number():
    # "Table" queda fuera del <ref>: la referencia ocupa solo el número.
    p = parse_paragraph(make_p('Table <ref type="table" target="#tab_0">2</ref> shows'))
    assert p.text == "Table 2 shows"
    assert ref_texts(p) == ["2"]
    assert p.references[0].target_reference == "tab_0"


def test_reference_without_target():
    # GROBID no siempre liga la cita con la bibliografía: 376 casos en el corpus.
    p = parse_paragraph(
        make_p('external devices <ref type="bibr" target="#b24">[25,</ref><ref type="bibr">26]</ref>, for')
    )
    assert [r.target_reference for r in p.references] == ["b24", None]
    assert ref_texts(p) == ["[25,", "26]"]


def test_paragraph_starting_with_reference():
    # Si el <p> empieza con <ref>, paragraph.text es None en lxml.
    p = parse_paragraph(make_p('<ref type="bibr" target="#b0">[1]</ref> proposed X.'))
    assert p.text == "[1] proposed X."
    assert p.references[0].start == 0


def test_url_reference():
    p = parse_paragraph(
        make_p('Code at <ref type="url" target="https://github.com/x/y">https://github.com/x/y</ref>.')
    )
    assert p.references[0].type == "url"
    assert p.references[0].target_reference == "https://github.com/x/y"


# ---------- invariantes sobre los TEI reales ----------
# Si cambias el texto al convertir (normalizar ligaduras, espacios, etc.),
# la primera comparación tiene que usar la misma normalización.


def paragraphs_of(tei_path):
    root = etree.parse(tei_path).getroot()
    return root.findall(".//t:abstract//t:p", NS) + root.findall(".//t:body/t:div/t:p", NS)


@pytest.mark.skipif(not TEI_FILES, reason="no hay TEI en data/raw/tei (corre scripts/grobid_batch.sh)")
@pytest.mark.parametrize("tei_path", TEI_FILES, ids=lambda p: p.name.removesuffix(".tei.xml"))
def test_real_paragraphs_keep_text_and_positions(tei_path):
    for p_elem in paragraphs_of(tei_path):
        p = parse_paragraph(p_elem)
        assert p.text == "".join(p_elem.itertext())

        refs = p_elem.findall("t:ref", NS)
        assert len(p.references) == len(refs)
        for r, ref_elem in zip(p.references, refs):
            assert p.text[r.start : r.end] == "".join(ref_elem.itertext())
