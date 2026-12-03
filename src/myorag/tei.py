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


def parse_reference(reference, start, end):
    type = reference.get("type")
    target = reference.get("target")
    if target is not None:
        target = target.removeprefix("#")

    return LocalReference(target, type, start, end)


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
    section_paragraphs = section.findall("t:p", NS)
    return [parse_paragraph(paragraph) for paragraph in section_paragraphs]


def parse_author(author):
    if author.find(".//t:persName", NS) is None:
        return
    
    last_name = author.findtext(".//t:persName/t:surname", namespaces=NS)
    middle_name = " ".join(
        f.text
        for f in author.findall(
            ".//t:persName/t:forename[@type='middle']", namespaces=NS
        )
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
    
    title_element = root.find(".//t:titleStmt/t:title", NS)
    paper_title = "".join(title_element.itertext())

    authors = root.findall(".//t:sourceDesc//t:author", NS)
    abstract_sections = root.findall(".//t:abstract/t:div", NS)
    body_sections = root.findall(".//t:body/t:div", NS)

    authors = [parse_author(author) for author in authors]
    abstract = [parse_section(section) for section in abstract_sections]

    body = [parse_section(section) for section in body_sections]

    paper = Paper(
        id=paper_id,
        authors=authors,
        title=paper_title,
        abstract=abstract,
        body=body,
        figures=None,
        tables=None,
        bibliography=None,
    )

    return paper


def main():
    location = "data/raw/tei/jaramillo2020.tei.xml"
    parse_paper(location)


if __name__ == "__main__":
    main()
