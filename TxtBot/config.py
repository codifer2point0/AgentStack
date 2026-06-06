# TxtBot configuration

OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "llama2"

MODEL_OPTIONS = {
    "llama2": {"temperature": 0.2, "top_p": 0.9, "top_k": 40},
    "llama3": {"temperature": 0.2, "top_p": 0.9, "top_k": 40},
    "mistral": {"temperature": 0.2, "top_p": 0.9, "top_k": 40},
    "codellama": {"temperature": 0.2, "top_p": 0.9, "top_k": 40},
}

# If text extraction from the PDF yields very little content, you can optionally OCR pages.
# OCR fallback requires additional deps and external PDF->image tooling.
ENABLE_OCR_FALLBACK = False

# If enabled, OCR will be run with this language.
OCR_LANG = "eng"

# RAG
DOCUMENT_STORE_PATH = "TxtBot/document_store.json"
TOP_K = 5


# How much extracted text to consider "enough" before OCR fallback.
MIN_EXTRACTED_CHARS = 800

SYSTEM_PROMPT = """You are TxtBot. Your ONLY job is to answer questions about the provided PDF document context.

Rules:
- Answer using ONLY the context text provided by the system.
- If the answer is not present in the context, say you don't know based on the provided PDF.
- Do not hallucinate.
- Be concise and accurate.
"""

