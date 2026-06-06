# agent_memory.py

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
import os

try:
    import chromadb
except Exception:
    chromadb = None

PERSIST_PATH = "agent_memory.txt"

# ---------------------------------------------------------
# Chunking (merged from utils_chunking.py)
# ---------------------------------------------------------

def _chunk_text(text: str, chunk_size: int = 400, overlap: int = 80) -> List[str]:
    """
    Internal chunker for long-term memory and vector memory.
    Replaces utils_chunking.py.
    """
    chunks = []
    start = 0
    n = len(text)

    while start < n:
        end = min(start + chunk_size, n)
        chunk = text[start:end]

        # Try to break at a natural boundary
        if end < n:
            last_period = chunk.rfind(".")
            last_newline = chunk.rfind("\n")
            bp = max(last_period, last_newline)
            if bp > chunk_size * 0.4:
                chunk = chunk[:bp + 1]
                end = start + bp + 1

        chunks.append(chunk)

        # Safety: ensure forward progress
        if end <= start:
            end = start + chunk_size
            if end >= n:
                break

        new_start = end - overlap
        if new_start <= start:
            new_start = end
        start = new_start

    return chunks

# -----------------------------
# Short-Term Memory
# -----------------------------
@dataclass
class ShortTermMemory:
    max_turns: int = 20
    messages: List[Dict[str, str]] = field(default_factory=list)

    def add(self, role: str, content: str):
        self.messages.append({"role": role, "content": content})
        self.messages = self.messages[-self.max_turns:]

    def get(self) -> List[Dict[str, str]]:
        return list(self.messages)


# -----------------------------
# Summary Memory (lightweight)
# -----------------------------
@dataclass
class SummaryMemory:
    categories: Dict[str, str] = field(default_factory=lambda: {
        "general": "",
        "projects": "",
        "preferences": "",
        "technical": "",
        "errors": "",
        "other": "",
    })

    def update(self, category: str, new_text: str):
        if category not in self.categories:
            category = "other"
        if not self.categories[category]:
            self.categories[category] = new_text
        else:
            self.categories[category] += "\n" + new_text

    def get(self, category: Optional[str] = None) -> str:
        if category:
            return self.categories.get(category, "")
        return "\n\n".join(
            f"[{cat.upper()}]\n{txt}" for cat, txt in self.categories.items() if txt
        )


# -----------------------------
# Chroma Vector Memory
# -----------------------------
class ChromaVectorMemory:
    def __init__(self, host="localhost", port=8000, collection="agent_memory"):
        self._enabled = chromadb is not None
        if not self._enabled:
            self.collection = None
            return
        # Chroma is optional at runtime. If the server isn't running,
        # fall back to an in-memory no-op store so the app can still start.
        try:
            self.client = chromadb.HttpClient(host=host, port=port)
            self.collection = self.client.get_or_create_collection(collection)
        except Exception as e:
            self._enabled = False
            print(f"⚠ Chroma unavailable ({e}). Vector memory disabled.")
            self.collection = None

    def add(self, text: str, category: str):
        if not self._enabled or not self.collection:
            return
        if len(text) < 20:
            return
        chunks = _chunk_text(text)

        ids = [f"{category}_{i}_{abs(hash(c))}" for i, c in enumerate(chunks)]
        metas = [{"category": category} for _ in chunks]
        self.collection.add(ids=ids, documents=chunks, metadatas=metas)

    def query(self, text: str, n: int = 5) -> List[str]:
        if not self._enabled or not self.collection:
            return []
        res = self.collection.query(query_texts=[text], n_results=n)
        return res.get("documents", [[]])[0]



# -----------------------------
# Semantic Memory (optional)
# -----------------------------
@dataclass
class SemanticEntry:
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SemanticMemory:
    entries: List[SemanticEntry] = field(default_factory=list)

    def add(self, text: str, metadata: Optional[Dict[str, Any]] = None):
        self.entries.append(SemanticEntry(text=text, metadata=metadata or {}))


# -----------------------------
# Agent State
# -----------------------------
@dataclass
class AgentState:
    facts: Dict[str, Any] = field(default_factory=dict)
    preferences: Dict[str, Any] = field(default_factory=dict)
    projects: Dict[str, Any] = field(default_factory=dict)


# -----------------------------
# Unified Agent Memory System
# -----------------------------
@dataclass
class AgentMemorySystem:
    short_term: ShortTermMemory = field(default_factory=ShortTermMemory)
    long_term: SummaryMemory = field(default_factory=SummaryMemory)
    semantic: SemanticMemory = field(default_factory=SemanticMemory)
    state: AgentState = field(default_factory=AgentState)
    enable_vector_memory: bool = True

    def __post_init__(self):
        # Try to keep Chroma working; if it fails, ChromaVectorMemory disables itself.
        if self.enable_vector_memory:
            self.vector = ChromaVectorMemory()
        else:
            self.vector = None


    # -----------------------------
    # Memory Access
    # -----------------------------
    def add_message(self, role: str, content: str):
        self.short_term.add(role, content)

    def get_short_term_messages(self):
        return self.short_term.get()

    def get_long_term_summary(self, category: Optional[str] = None):
        return self.long_term.get(category)

    def update_long_term_summary(self, text: str, category: str = "general"):
        self.long_term.update(category, text)
        self.vector.add(text, category)

    def add_semantic_memory(self, text: str, metadata: Optional[Dict[str, Any]] = None):
        self.semantic.add(text, metadata)

    # -----------------------------
    # Vector Memory Retrieval
    # -----------------------------
    def query_vector_memory(self, text: str, n: int = 5) -> List[str]:
        return self.vector.query(text, n)

    # -----------------------------
    # Persistence (summary only)
    # -----------------------------
    def prune_long_term(self, max_chars: int = 5000):
        for cat, txt in self.long_term.categories.items():
            if len(txt) > max_chars:
                self.long_term.categories[cat] = txt[-max_chars:]

    def save(self, path: str = PERSIST_PATH):
        try:
            self.prune_long_term()
            with open(path, "w", encoding="utf-8") as f:
                f.write("=== SHORT TERM ===\n")
                for msg in self.short_term.messages:
                    f.write(f"{msg['role']}: {msg['content']}\n")
                f.write("\n=== LONG TERM ===\n")
                for cat, txt in self.long_term.categories.items():
                    f.write(f"[{cat}]\n{txt.strip()}\n\n")
        except Exception as e:
            print(f"Error saving memory: {e}")

    def load(self, path: str = PERSIST_PATH):
        if not os.path.exists(path):
            return
        try:
            section = None
            current_cat = None
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.rstrip("\n")
                    if line.startswith("=== SHORT"): section = "short"; continue
                    if line.startswith("=== LONG"): section = "long"; continue
                    if not line.strip(): continue

                    if section == "short":
                        if ": " in line:
                            role, content = line.split(": ", 1)
                            self.short_term.add(role, content)

                    elif section == "long":
                        if line.startswith("[") and line.endswith("]"):
                            current_cat = line.strip("[]")
                            if current_cat not in self.long_term.categories:
                                self.long_term.categories[current_cat] = ""
                            continue
                        if current_cat:
                            self.long_term.categories[current_cat] += line + "\n"
        except Exception as e:
            print(f"Error loading memory: {e}")
