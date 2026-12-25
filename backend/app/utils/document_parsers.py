import csv
import io
import xml.etree.ElementTree as ET
import zipfile

from pypdf import PdfReader


class DocumentParser:
    @staticmethod
    def parse_txt(content_bytes: bytes) -> str:
        return content_bytes.decode("utf-8", errors="ignore")

    @staticmethod
    def parse_csv(content_bytes: bytes) -> str:
        try:
            text = content_bytes.decode("utf-8", errors="ignore")
            reader = csv.reader(io.StringIO(text))
            rows = list(reader)
            if not rows:
                return "Empty CSV file"

            markdown_table = []
            header = rows[0]
            markdown_table.append("| " + " | ".join(header) + " |")
            markdown_table.append("| " + " | ".join(["---"] * len(header)) + " |")
            for row in rows[1:50]:
                padded_row = row + [""] * (len(header) - len(row))
                markdown_table.append("| " + " | ".join(padded_row) + " |")
            return "\n".join(markdown_table)
        except Exception as e:
            return f"Error parsing CSV file: {str(e)}"

    @staticmethod
    def parse_pdf(content_bytes: bytes) -> str:
        try:
            reader = PdfReader(io.BytesIO(content_bytes))
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n".join(text_parts)
        except Exception as e:
            return f"Error parsing PDF file: {str(e)}"

    @staticmethod
    def parse_docx(content_bytes: bytes) -> str:
        try:
            with zipfile.ZipFile(io.BytesIO(content_bytes)) as docx_zip:
                xml_content = docx_zip.read("word/document.xml")
                root = ET.fromstring(xml_content)
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                text_parts = []
                for p in root.findall(".//w:p", ns):
                    p_text = [t.text for t in p.findall(".//w:t", ns) if t.text]
                    if p_text:
                        text_parts.append("".join(p_text))
                return "\n".join(text_parts)
        except Exception as e:
            return f"Error parsing DOCX file: {str(e)}"

    @classmethod
    def parse_file(cls, filename: str, content_bytes: bytes) -> str:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext == "txt":
            return cls.parse_txt(content_bytes)
        if ext == "csv":
            return cls.parse_csv(content_bytes)
        if ext == "pdf":
            return cls.parse_pdf(content_bytes)
        if ext == "docx":
            return cls.parse_docx(content_bytes)
        raise ValueError(f"Unsupported text extraction format: .{ext}")
