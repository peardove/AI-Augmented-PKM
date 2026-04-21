"""
上传文件的文本提取工具，支持 txt/md/docx/pdf。
"""
from io import BytesIO
from pathlib import Path

import fitz
from docx import Document
from fastapi import HTTPException


def decode_text_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "gbk"):
        try:
            return raw_bytes.decode(encoding)
        except Exception:
            continue
    return raw_bytes.decode("utf-8", errors="ignore")


def parse_uploaded_file_text(filename: str, raw_bytes: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix in (".txt", ".md", ".markdown"):
        return decode_text_bytes(raw_bytes)
    if suffix == ".docx":
        document = Document(BytesIO(raw_bytes))
        lines: list[str] = []
        for paragraph in document.paragraphs:
            text_line = (paragraph.text or "").strip()
            if text_line:
                lines.append(text_line)
        for table in document.tables:
            for row in table.rows:
                cells = [((cell.text or "").strip()) for cell in row.cells]
                cells = [cell for cell in cells if cell]
                if cells:
                    lines.append(" | ".join(cells))
        return "\n".join(lines)
    if suffix == ".pdf":
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        pages: list[str] = []
        for page in doc:
            pages.append(page.get_text("text"))
        return "\n".join(pages)
    if suffix == ".doc":
        raise HTTPException(status_code=400, detail="暂不支持 .doc（老格式），请先另存为 .docx 后再上传")
    raise HTTPException(status_code=400, detail="暂不支持该文件类型，仅支持 txt/md/docx/pdf")
