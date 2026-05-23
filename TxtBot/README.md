# TxtBot

TxtBot reviews PDF documents and answers questions about them.

## What it does
- Ingests PDFs (text extraction)
- Chunks + stores extracted text (reuses `rag.py` DocumentStore)
- Answers questions using Ollama, grounded strictly on retrieved PDF context

## Requirements
- Python packages listed in `TxtBot/requirements.txt`
- Ollama running (see `docker-compose.yml` in the root, if you use it)

Optional OCR fallback:
- Requires additional dependencies and PDF->image tooling. Disabled by default.

## Install
From repo root:
```bash
pip install -r TxtBot/requirements.txt
```

## Run
```bash
python TxtBot/txtbot.py
```

### Usage
```text
/ingest John Deere 210.pdf
/ask What does the document say about ...?
/status
/clear
/quit
```

