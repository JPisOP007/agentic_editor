# Agentic Editor (Groq Edition)

Refactored from Gemini-based implementation to use the Groq API (Llama / Mixtral models). Supports interactive agentic editing, debugging, and tool-augmented code modification with ability to operate on workspace-relative or absolute file paths (no import required).

## Features
- Tool-using AI agent (list/read/write/run/backup/restore files)
- Groq model fallback sequence (llama3-70b-8192 → llama3-8b-8192 → mixtral-8x7b-32768)
- `.env` support via `python-dotenv`
- Absolute path support for reading/writing/running outside the internal workspace
- Backups created with `.backup` suffix next to original file
- Two tiers:
  - `SimpleAgenticEditor` (basic debugging workflow)
  - `EnhancedAgenticEditor` (richer problem solving & external tooling)
  - Lightweight Retrieval-Augmented Generation (RAG) over workspace files to reduce prompt bloat
    - RAG modes: `none`, `light` (keyword heuristic), `tfidf` (scikit-learn cosine similarity)

## Setup
1. Create and activate a virtual environment (recommended)
2. Install dependencies:
```bash
pip install -r requirements.txt
```
3. Copy `.env.example` to `.env` and set your key:
```
GROQ_API_KEY=sk_your_key_here
```
4. The interactive session auto-loads `.env` before prompting. If it says no key found, verify:
  - The file is named exactly `.env`
  - It resides in the same directory where you run `python agentic_editor_2.py`
  - No extra quotes around the key

## Run Demo (Simple Editor)
```bash
python run_demo.py
```

## Run Enhanced Interactive Session
```bash
python agentic_editor_2.py
```
(Starts `interactive_session()` automatically via `__main__` guard.)

## Using Absolute Paths
You can ask the enhanced editor (tool or interactive form) to:
- `read_file("C:/full/path/to/file.py")`
- `write_file("C:/full/path/to/new_script.py", '''print(123)''')`
- `run_code("C:/full/path/to/file.py")`

If a path is not absolute, it is treated relative to the internal `./workspace` directory.

## Backups
Calling `backup_file("file.py")` creates `file.py.backup` alongside the original. Restore with `restore_backup("file.py")`.

## Notes
- Temperature kept low (0.2) for deterministic tool planning.
- Adaptive context management: bounded in-memory history + retrieval of only the most relevant file excerpts.
- `write_file` pattern matching supports multiline triple-quoted content.
 - Optional verbose debug logging (disabled by default).

### Adaptive Context & RAG
The enhanced editor now avoids 413 "request too large" errors by:
1. Maintaining only the last `max_history` exchanges.
2. Retrieval-Augmented Generation (RAG) modes:
  - `none`: disable retrieval
  - `light`: keyword overlap scoring
  - `tfidf`: chunked TF-IDF vector space + cosine similarity (requires scikit-learn)
3. Capping retrieved excerpt characters via `retrieval_chars`.
4. Heuristic token estimation + trimming earlier history when over `max_input_tokens`.
5. Automatic model fallback & retry on 413.

### Configuration (EnhancedAgenticEditor)
Constructor keyword args:
```python
EnhancedAgenticEditor(
  api_key=None,
  workspace_dir="./workspace",
  verbose=False,
  rag_enabled=True,
  rag_mode="light",  # one of: none | light | tfidf
  max_history=18,
  retrieval_chars=8000,
  max_input_tokens=9000,
)
```
Tune these to control memory and token usage.

## Future Ideas
- Streaming token output for responsiveness
- Structured tool invocation via JSON schema
- Add tests for regex parsing robustness

## Troubleshooting
| Issue | Fix |
|-------|-----|
| Missing groq module | `pip install -r requirements.txt` |
| API key error | Ensure `.env` loaded and `GROQ_API_KEY` set |
| Permissions editing absolute path | Run shell with correct filesystem permissions |
| Want better retrieval relevance | Install scikit-learn and set `rag_mode='tfidf'` |
| Still seeing 413 errors | Lower `max_history`, `retrieval_chars`, or set `rag_mode='tfidf'` + reduce large file sizes |

Enjoy hacking with Groq-powered agentic tooling!
