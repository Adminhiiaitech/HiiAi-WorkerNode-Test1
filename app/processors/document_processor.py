import io
from PyPDF2 import PdfReader
from docx import Document
from app.core.logger import get_logger

logger = get_logger(__name__)


def extract_pdf_text(content: bytes) -> str:
    logger.info("Extracting text from PDF document")
    reader = PdfReader(io.BytesIO(content))
    text = "\n".join([p.extract_text() or "" for p in reader.pages])
    logger.info(
        "Extracted PDF text from %s pages with %s characters",
        len(reader.pages),
        len(text),
    )
    return text


def extract_docx_text(content: bytes) -> str:
    logger.info("Extracting text from DOCX document")
    doc = Document(io.BytesIO(content))
    texts = []

    for p in doc.paragraphs:
        if p.text.strip():
            texts.append(p.text.strip())

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    texts.append(cell.text.strip())

    text = "\n".join(texts)
    logger.info(
        "Extracted DOCX text from %s paragraphs, %s tables, and %s characters",
        len(doc.paragraphs),
        len(doc.tables),
        len(text),
    )
    return text
