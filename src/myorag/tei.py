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
        target = target.replace("#", "")
    
    return LocalReference(id, type, start, end)


def parse_paragraph(paragraph):
    
    text = paragraph.text
    references = []
    for ref in paragraph:
        start = len(text)
        text += ref.text or ""
        end = len(text)
        text += ref.tail or ""
        references.append(parse_reference(ref, start, end))

    print(text)
    return Paragraph(text, references)


def parseSection(section):
    section_paragraphs = section.findall("t:p", NS)
    for paragraph in section_paragraphs:
        parse_paragraph(paragraph)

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
    
    paper_title = root.find(".//t:titleStmt/t:title", NS).text
    authors = root.findall(".//t:sourceDesc//t:author", NS)
    abstract = root.find(".//t:abstract", NS)
    sections = root.findall(".//t:body/t:div", NS)
    
    print(paper_title)
    for section in sections:
        parseSection(section)
        break


def main():
    location = "data/raw/tei/jaramillo2020.tei.xml"
    parse_paper(location)


if __name__ == "__main__":
    main()