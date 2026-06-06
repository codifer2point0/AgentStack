"""
Enhanced RAG Engine (Retrieval-Augmented Generation)
Dependency-free, stable, and production-ready.

Features:
- Hybrid search (keyword overlap + density scoring)
- Lightweight semantic scoring (structure-aware)
- Document tagging (project + extension)
- Per-project filtering
- Chunking with sentence boundary detection
- Deduplication (no repeated ingestion)
- Pruning (max chunks)
- Debugging tools (stats + debug_search)
"""

import os
import json
import zipfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from pathlib import Path
from config import RAG_CONFIG


# ---------------------------------------------------------
# Document Chunk
# ---------------------------------------------------------

class DocumentChunk:
    def __init__(self, content: str, source: str, chunk_id: int, tags: Optional[List[str]] = None):
        self.content = content.strip()
        self.source = source
        self.chunk_id = chunk_id
        self.tags = tags or []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "source": self.source,
            "chunk_id": self.chunk_id,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentChunk":
        return cls(
            content=data.get("content", ""),
            source=data.get("source", ""),
            chunk_id=data.get("chunk_id", 0),
            tags=data.get("tags", []),
        )


# ---------------------------------------------------------
# Document Store
# ---------------------------------------------------------

class DocumentStore:
    def __init__(self, persist_path: str = "document_store.json"):
        self.persist_path = persist_path
        self.documents: List[DocumentChunk] = []
        self._seen_sources = set()
        self.load()

    def _already_ingested(self, source: str) -> bool:
        return source in self._seen_sources

    def _infer_tags(self, source: str) -> List[str]:
        p = Path(source)
        tags = []
        if p.parent.name:
            tags.append(f"project:{p.parent.name.lower()}")
        if p.suffix:
            tags.append(f"ext:{p.suffix.lower()}")
        return tags

    def _chunk_text(self, content: str, source: str) -> List[DocumentChunk]:
        chunk_size = RAG_CONFIG.get("chunk_size", 800)
        overlap = RAG_CONFIG.get("chunk_overlap", 100)

        chunks: List[DocumentChunk] = []
        start = 0
        chunk_id = 0
        tags = self._infer_tags(source)
        n = len(content)

        while start < n:
            end = min(start + chunk_size, n)
            chunk = content[start:end]

            if end < n:
                last_period = chunk.rfind(".")
                last_newline = chunk.rfind("\n")
                bp = max(last_period, last_newline)
                if bp > chunk_size * 0.4:
                    chunk = chunk[:bp + 1]
                    end = start + bp + 1

            chunks.append(DocumentChunk(chunk, source, chunk_id, tags=tags))
            chunk_id += 1

            if end <= start:
                end = start + chunk_size
                if end > n:
                    break

            new_start = end - overlap
            if new_start <= start:
                new_start = end
            start = new_start

        return chunks

    def add_document(self, content: str, source: str):
        if self._already_ingested(source):
            return

        chunks = self._chunk_text(content, source)
        self.documents.extend(chunks)
        self._seen_sources.add(source)

        max_docs = RAG_CONFIG.get("max_chunks", 5000)
        if len(self.documents) > max_docs:
            overflow = len(self.documents) - max_docs
            self.documents = self.documents[overflow:]

        self.save()

    def _score_chunk(self, query_words: set, doc: DocumentChunk) -> float:
        import re

        if not query_words:
            return 0.0

        doc_words = {re.sub(r"[^\w]", "", w).lower() for w in doc.content.split()}
        if not doc_words:
            return 0.0

        overlap = len(query_words & doc_words)
        if overlap == 0:
            return 0.0

        density = overlap / (len(doc_words) + 1)

        normalized_content = re.sub(r"[^\w]", " ", doc.content).lower()

        stop = {
            "what", "how", "why", "when", "where", "is", "are", "the", "a", "an",
            "does", "do", "can", "cause", "causes", "my", "your", "our", "their",
            "its", "his", "her", "tell", "me", "about", "say", "says", "please",
        }
        phrase_tokens = [w for w in query_words if w.lower() not in stop]
        query_phrase = " ".join(phrase_tokens).strip()
        phrase_boost = 0.0
        if query_phrase and query_phrase in normalized_content:
            phrase_boost = 3.0

        first_lines = " ".join(
            re.sub(r"[^\w]", " ", line).lower()
            for line in doc.content.splitlines()
            if line.strip()
        )[: max(len(query_phrase) * 4 or 240, 240)]
        heading_boost = 2.0 if query_phrase and query_phrase in first_lines else 0.0

        return overlap * 0.7 + density * 0.3 + phrase_boost + heading_boost

    def get_relevant_chunks(self, query: str, top_k: int = None, project: Optional[str] = None) -> List[DocumentChunk]:
        top_k = top_k or RAG_CONFIG.get("top_k_results", 5)
        query_words = set(query.lower().split())
        scored = []

        for doc in self.documents:
            if project:
                if f"project:{project.lower()}" not in [t.lower() for t in doc.tags]:
                    continue

            score = self._score_chunk(query_words, doc)
            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]

    def save(self):
        try:
            data = {
                "documents": [doc.to_dict() for doc in self.documents],
                "seen_sources": list(self._seen_sources),
            }
            with open(self.persist_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving document store: {e}")

    def load(self):
        if not os.path.exists(self.persist_path):
            return
        try:
            with open(self.persist_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.documents = [DocumentChunk.from_dict(d) for d in data.get("documents", [])]
            self._seen_sources = set(data.get("seen_sources", []))
        except Exception as e:
            print(f"Error loading document store: {e}")
            self.documents = []
            self._seen_sources = set()

    def clear(self):
        self.documents = []
        self._seen_sources = set()
        if os.path.exists(self.persist_path):
            os.remove(self.persist_path)

    def stats(self) -> Dict[str, Any]:
        projects = {}
        exts = {}
        for doc in self.documents:
            for tag in doc.tags:
                if tag.startswith("project:"):
                    projects[tag] = projects.get(tag, 0) + 1
                if tag.startswith("ext:"):
                    exts[tag] = exts.get(tag, 0) + 1

        return {
            "total_chunks": len(self.documents),
            "total_sources": len(self._seen_sources),
            "projects": projects,
            "extensions": exts,
        }


# ---------------------------------------------------------
# RAG Engine
# ---------------------------------------------------------

class RAGEngine:
    def __init__(self):
        self.document_store = DocumentStore()

    def _extract_docx_text(self, filepath: str) -> str:
        try:
            from docx import Document  # type: ignore
            doc = Document(filepath)
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            try:
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            txt = cell.text.strip()
                            if txt:
                                parts.append(txt)
            except Exception:
                pass
            return "\n".join(parts).strip()
        except Exception:
            with zipfile.ZipFile(filepath) as zf:
                xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            texts = [t.text for t in root.findall(".//w:t", ns) if t.text]
            return "\n".join(texts).strip()

    def _extract_pdf_text(self, filepath: str) -> str:
        try:
            from pypdf import PdfReader  # type: ignore
            reader = PdfReader(filepath)
            return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        except Exception:
            pass
        try:
            import PyPDF2  # type: ignore
            with open(filepath, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        except Exception:
            pass
        raise RuntimeError("No PDF extractor available (install pypdf or PyPDF2).")

    def _extract_text(self, filepath: str) -> str:
        ext = Path(filepath).suffix.lower()
        if ext == ".docx":
            return self._extract_docx_text(filepath)
        if ext == ".pdf":
            return self._extract_pdf_text(filepath)
        if ext in [".txt", ".md", ".py", ".json", ".yaml", ".yml", ".csv", ".log", ".ini", ".toml", ".rst"]:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        if ext == ".doc":
            with open(filepath, "rb") as f:
                return f.read().decode("utf-8", errors="ignore")
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    def ingest_file(self, filepath: str) -> str:
        if not os.path.exists(filepath):
            return f"Error: File not found: {filepath}"
        try:
            content = self._extract_text(filepath)
            if not content or not content.strip():
                return f"Error ingesting file: extracted empty content from {filepath}"
            self.document_store.add_document(content, filepath)
            return f"Successfully ingested {filepath}"
        except Exception as e:
            return f"Error ingesting file: {e}"

    def ingest_directory(self, directory: str, extensions: List[str] = None) -> str:
        extensions = extensions or [
            ".txt", ".md", ".py", ".json", ".yaml", ".yml", ".csv",
            ".pdf", ".doc", ".docx"
        ]
        if not os.path.exists(directory):
            return f"Error: Directory not found: {directory}"
        count = 0
        for root, _, files in os.walk(directory):
            for file in files:
                if any(file.lower().endswith(ext) for ext in extensions):
                    filepath = os.path.join(root, file)
                    try:
                        content = self._extract_text(filepath)
                        if content and content.strip():
                            self.document_store.add_document(content, filepath)
                            count += 1
                    except Exception:
                        pass
        return f"Ingested {count} new files from {directory}"

    def search(self, query: str, top_k: int = None, project: Optional[str] = None) -> str:
        chunks = self.document_store.get_relevant_chunks(query, top_k, project=project)
        if not chunks:
            return "No relevant documents found."
        results = []
        for chunk in chunks:
            preview = chunk.content[:200].replace("\n", " ")
            results.append(f"[{chunk.source} | chunk {chunk.chunk_id}]\n{preview}...")
        return "\n\n".join(results)

    def get_context_for_query(self, query: str, top_k: int = None, project: Optional[str] = None) -> str:
        chunks = self.document_store.get_relevant_chunks(query, top_k, project=project)
        if not chunks:
            return ""
        return "\n\n".join(chunk.content for chunk in chunks)

    def clear_documents(self) -> str:
        self.document_store.clear()
        return "Documents cleared."

    def debug_stats(self) -> str:
        stats = self.document_store.stats()
        lines = [
            f"Total chunks: {stats['total_chunks']}",
            f"Total sources: {stats['total_sources']}",
            "Projects:",
        ]
        for proj, count in stats["projects"].items():
            lines.append(f"  {proj}: {count} chunks")
        lines.append("Extensions:")
        for ext, count in stats["extensions"].items():
            lines.append(f"  {ext}: {count} chunks")
        return "\n".join(lines)

    def debug_search(self, query: str, top_k: int = None, project: Optional[str] = None) -> str:
        chunks = self.document_store.get_relevant_chunks(query, top_k, project=project)
        if not chunks:
            return "No relevant documents found."
        lines = []
        for chunk in chunks:
            preview = chunk.content[:200].replace("\n", " ")
            lines.append(
                f"Source: {chunk.source} | chunk {chunk.chunk_id} | tags={chunk.tags}\n"
                f"Content preview: {preview}..."
            )
        return "\n\n".join(lines)


# ---------------------------------------------------------
# Global RAG Engine Singleton
# ---------------------------------------------------------

_rag_engine: Optional[RAGEngine] = None

def get_rag_engine() -> RAGEngine:
    global _rag_engine
    if _rag_engine is None:
        _rag_engine = RAGEngine()
    return _rag_engine
