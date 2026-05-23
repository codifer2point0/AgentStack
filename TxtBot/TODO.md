# TxtBot TODO

- [x] Create `TxtBot/` directory scaffold (txtbot.py, config, README)
- [x] Implement `TxtBot/txtbot.py` CLI that:
  - [x] Connects to Ollama
  - [x] Supports `/ingest`, `/ask`, `/status`, `/clear`, `/quit`
- [x] Implement PDF ingestion module `TxtBot/pdf_ingest.py`:
  - [x] Extract text from PDF using PyMuPDF
  - [x] Detect low/empty extraction and (optional) OCR fallback
- [x] Reuse root `rag.py` DocumentStore for chunking + retrieval
- [x] Add dedicated prompt that answers ONLY from retrieved PDF context
- [x] Add `TxtBot/requirements.txt`
- [x] Add `TxtBot/README.md` with run instructions
- [ ] Quick test using `John Deere 210.pdf`: ingest then ask a query


