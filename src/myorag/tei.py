from pathlib import Path

from lxml import etree

from myorag.schema import (
    Author,
    BibReference,
    Figure,
    LocalReference,
    Paper,
    Paragraph,
    Section,
    Table,
)

NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def parse_reference(reference, start, end):
    ref_type = reference.get("type")
    target = reference.get("target")
    if target is not None:
        target = target.removeprefix("#")

    return LocalReference(target, ref_type, start, end)


def parse_figure(figure):
    fig_id = figure.get(XML_ID)

    header_element = figure.find("t:head", NS)
    header = "".join(header_element.itertext()) if header_element is not None else None
    footer_element = figure.find("t:figDesc", NS)
    footer = parse_paragraph(footer_element) if footer_element is not None else None
    return Figure(id=fig_id, header=header, footer=footer)


def parse_table(table):
    table_id = table.get(XML_ID)

    header_element = table.find("t:head", NS)
    header = "".join(header_element.itertext()) if header_element is not None else None
    footer_element = table.find("t:figDesc", NS)
    footer = parse_paragraph(footer_element) if footer_element is not None else None
    row_elements = table.findall("t:table/t:row", NS)
    rows = []
    for row in row_elements:
        parsed_row = [cell.text for cell in row.findall("t:cell", NS) if cell.text]
        rows.append(parsed_row)

    notes = table.findall(".//t:note", NS)

    note = " ".join("".join(el.text for el in notes if el.text).split())
    note = None if note == "" else note

    table = Table(id=table_id, header=header, footer=footer, notes=note, rows=rows)
    return table


def parse_paragraph(paragraph):

    text = paragraph.text or ""
    references = []
    for ref in paragraph:
        start = len(text)
        text += ref.text or ""
        end = len(text)
        text += ref.tail or ""
        references.append(parse_reference(ref, start, end))

    return Paragraph(text, references)


def parse_section(section):
    head = section.find("t:head", NS)
    if head is not None:
        title = "".join(head.itertext())
        number = head.get("n")
    else:
        title = None
        number = None
    section_paragraphs = section.findall("t:p", NS)
    paragraphs = [parse_paragraph(paragraph) for paragraph in section_paragraphs]
    return Section(title=title, number=number, paragraphs=paragraphs)


def parse_author(author):

    last_name = author.findtext(".//t:persName/t:surname", namespaces=NS)
    middle_name = " ".join(
        f.text
        for f in author.findall(".//t:persName/t:forename[@type='middle']", NS)
        if f.text
    )
    middle_name = None if middle_name == "" else middle_name
    first_name = author.findtext(
        ".//t:persName/t:forename[@type='first']", namespaces=NS
    )

    return Author(first_name, middle_name, last_name)


def parse_paper(location):
    """Parses a paper from a TEI format into the schema defined in schema.py

    Parameters
    --------------
    location: {Path, str}
        Location for the paper to be parsed

    Returns
    --------------
    parsed: Paper
        Dataclass Paper as defined in schema.py
    """
    location = Path(location)
    root = etree.parse(location).getroot()

    paper_id = location.name.removesuffix(".tei.xml")

    paper_title = "".join(root.find(".//t:titleStmt/t:title", NS).itertext())

    authors_list = root.findall(".//t:sourceDesc//t:author", NS)
    abstract_sections = root.findall(".//t:abstract/t:div", NS)
    body_sections = root.findall(".//t:body/t:div", NS)

    figures_list = root.xpath(".//t:body/t:figure[not(@type)]", namespaces=NS)
    tables_list = root.findall(".//t:body/t:figure[@type='table']", NS)

    figures = [parse_figure(figure) for figure in figures_list]
    tables = [parse_table(table) for table in tables_list]
    authors = [parse_author(author) for author in authors_list]
    abstract = [parse_section(section) for section in abstract_sections]

    body = [parse_section(section) for section in body_sections]

    paper = Paper(
        id=paper_id,
        authors=authors,
        title=paper_title,
        abstract=abstract,
        body=body,
        figures=figures,
        tables=tables,
        bibliography=None,
    )

    return paper


def main():
    location = "data/raw/tei/jaramillo2020.tei.xml"
    parse_paper(location)


if __name__ == "__main__":
    main()
