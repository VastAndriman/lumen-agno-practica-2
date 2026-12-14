"""Indexa TXT, Markdown y PDF desde knowledge_docs/."""
from pathlib import Path
from agent import knowledge
from agno.knowledge.reader.pdf_reader import PDFReader
from agno.knowledge.reader.text_reader import TextReader
from agno.knowledge.chunking.fixed import FixedSizeChunking

folder = Path(__file__).parent / "knowledge_docs"
files = [p for p in folder.iterdir() if p.suffix.lower() in {".txt", ".md", ".pdf"}]
if not files:
    print("No hay documentos en knowledge_docs/")
for path in files:
    chunking = FixedSizeChunking(chunk_size=1000, overlap=150)
    reader = PDFReader(chunking_strategy=chunking) if path.suffix.lower() == ".pdf" else TextReader(chunking_strategy=chunking)
    knowledge.insert(name=path.name, path=str(path), reader=reader)
    print(f"Indexado: {path.name}")
