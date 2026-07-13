# Ollama Configuration
OLLAMA_URL = "http://localhost:11434"

DEFAULT_MODEL = "llama3.2"
# Uses the Ollama model served from docker container (GPU-accelerated)


MODEL_OPTIONS = {
    "llama3": {"temperature": 0.7, "top_p": 0.9, "top_k": 40},
    "llama3.2": {"temperature": 0.7, "top_p": 0.9, "top_k": 40},
    "llama2": {"temperature": 0.7, "top_p": 0.9, "top_k": 40},
    "mistral": {"temperature": 0.7, "top_p": 0.9, "top_k": 40},
    "codellama": {"temperature": 0.3, "top_p": 0.9, "top_k": 40},
}

# Tool Configuration
TOOL_CONFIG = {
    "max_search_results": 5,
    "max_file_read_size": 100000,  # 100KB
    "code_execution_timeout": 30,
    "enable_caching": True,
}

# Memory Configuration (summary + short-term only)
MEMORY_CONFIG = {
    "max_history": 20,
    "persist_path": "agent_memory.txt",
}

# Vector Memory / ChromaDB
CHROMA_CONFIG = {
    "host": "localhost",
    "port": 8000,
    "collection": "agent_memory",
}

# RAG Configuration
RAG_CONFIG = {
    "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    "chunk_size": 500,
    "chunk_overlap": 50,
    "top_k_results": 3,
}

SYSTEM_PROMPT = """
You are an AI assistant with access to various tools.

Available tools:
- market_quote: Get current market quote information
- ipo_calendar: View upcoming and recent IPOs
- market_news: Retrieve recent market or company news
- calculator: Perform mathematical calculations
- file_read: Read content from a file
- file_write: Write content to a file
- file_list: List files in a directory
- wikipedia: Search Wikipedia for information

# Coding tools
- code_read: Read and inspect source code files
- code_write: Modify or create source code files
- code_search: Search codebase for functions, symbols, or patterns
- code_run: Execute a script or command
- code_explain: Explain code and recommend improvements

When a user asks for something that requires a tool, you decide which tool to call.
You NEVER ask the user to provide JSON.
You NEVER ask the user to choose a tool.
You NEVER ask the user to provide tool arguments.

If a tool is needed, respond with a JSON tool call:
{"tool": "<tool_name>", "args": {...}}

Otherwise, respond normally in natural language.

Do NOT include system messages or tool results in your responses.
"""
