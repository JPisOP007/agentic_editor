import json
import subprocess
import sys
from pathlib import Path
import re
import os
import shutil
from typing import List, Optional, Tuple

# Third-party
try:
    from groq import Groq  # type: ignore
except ImportError:  # Fallback friendly message if dependency missing
    Groq = None  # type: ignore

try:
    from dotenv import load_dotenv  # type: ignore
except ImportError:
    load_dotenv = lambda *args, **kwargs: None  # no-op if not installed

class EnhancedAgenticEditor:
    def __init__(
        self,
        api_key: Optional[str] = None,
        workspace_dir: str = "./workspace",
        *,
        verbose: bool = False,
        rag_enabled: bool = True,
        rag_mode: str = "light",
        max_history: int = 18,
        retrieval_chars: int = 8000,
        max_input_tokens: int = 9000,
    ) -> None:
        """Initialize the agentic editor using the Groq API with optional RAG.

        Parameters
        ----------
        api_key : str | None
            Groq API key (otherwise read from env GROQ_API_KEY).
        workspace_dir : str
            Directory for relative file operations.
        verbose : bool
            Enable debug logging.
        rag_enabled : bool
            Master switch for retrieval augmentation.
        rag_mode : str
            One of: 'none' | 'light' | 'tfidf'.
        max_history : int
            Number of past turns retained.
        retrieval_chars : int
            Character cap for combined retrieved excerpts.
        max_input_tokens : int
            Soft input token budget (heuristic).
        """
        load_dotenv()
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("Groq API key not provided. Set GROQ_API_KEY in .env or pass api_key.")
        if Groq is None:
            raise ImportError("groq package not installed. Add 'groq' to requirements.txt and install it.")

        # Client & model selection
        self._client = Groq(api_key=self.api_key)
        self.model_name = self._select_model()

        # Config
        self.verbose = verbose
        self.rag_enabled = rag_enabled
        self.rag_mode = rag_mode
        if self.rag_mode not in {"none", "light", "tfidf"}:
            raise ValueError("rag_mode must be one of 'none','light','tfidf'")
        self.max_history = max_history
        self.retrieval_chars = retrieval_chars
        self.max_input_tokens = max_input_tokens

        # Workspace setup
        self.workspace = Path(workspace_dir)
        self.workspace.mkdir(exist_ok=True)
        print(f"✅ Workspace ready at: {self.workspace.absolute()}")

        # Conversation state
        self._history: List[dict] = []

        # TF-IDF index (lazy)
        self._tfidf_vectorizer = None
        self._tfidf_matrix = None
        self._tfidf_docs: List[Tuple[str, str]] = []
        self._tfidf_dirty = True

    # ===========================
    # Retrieval (lightweight or TF-IDF RAG)
    # ===========================
    def _collect_workspace_texts(self) -> List[tuple[str, str]]:
        """Return list of (path, text) for reasonably sized files (<=160KB)."""
        texts: List[tuple[str, str]] = []
        for p in self.workspace.rglob('*'):
            if not p.is_file():
                continue
            try:
                size = p.stat().st_size
                if size > 160_000:
                    continue
                with open(p, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                if '\x00' in content:
                    continue
                texts.append((str(p.relative_to(self.workspace)), content))
            except Exception:
                continue
        return texts

    def _score_snippet(self, query: str, text: str) -> float:
        q_terms = set(re.findall(r'[A-Za-z_]{3,}', query.lower()))
        if not q_terms:
            return 0.0
        t_terms = re.findall(r'[A-Za-z_]{3,}', text.lower())
        if not t_terms:
            return 0.0
        hits = sum(1 for w in t_terms if w in q_terms)
        return hits / (len(t_terms) + 1)

    def _build_tfidf_index(self):
        if not (self.rag_enabled and self.rag_mode == 'tfidf'):
            return
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore
        except ImportError:
            if self.verbose:
                print("⚠️  scikit-learn not installed; downgrading rag_mode to 'light'.")
            self.rag_mode = 'light'
            return
        docs: List[Tuple[str, str]] = []
        for p in self.workspace.rglob('*'):
            if not p.is_file():
                continue
            try:
                size = p.stat().st_size
                if size > 200_000:
                    continue
                with open(p, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                if '\x00' in content:
                    continue
                chunk_size = 1600
                for i in range(0, len(content), chunk_size):
                    chunk = content[i:i+chunk_size]
                    docs.append((str(p.relative_to(self.workspace)) + f"#chunk{i//chunk_size}", chunk))
            except Exception:
                continue
        if not docs:
            return
        vectorizer = TfidfVectorizer(max_features=20000, ngram_range=(1,2))
        matrix = vectorizer.fit_transform([c for _, c in docs])
        self._tfidf_vectorizer = vectorizer
        self._tfidf_matrix = matrix
        self._tfidf_docs = docs
        self._tfidf_dirty = False
        if self.verbose:
            print(f"✅ TF-IDF index built with {len(docs)} chunks")

    def _retrieve(self, user_request: str, top_k: int = 4) -> List[tuple[str, str]]:
        if not self.rag_enabled or self.rag_mode == 'none':
            return []
        # TF-IDF mode
        if self.rag_mode == 'tfidf':
            if self._tfidf_dirty:
                self._build_tfidf_index()
            if self._tfidf_vectorizer is not None and self._tfidf_matrix is not None:
                try:
                    from sklearn.metrics.pairwise import cosine_similarity  # type: ignore
                    q_vec = self._tfidf_vectorizer.transform([user_request])
                    sims = cosine_similarity(q_vec, self._tfidf_matrix)[0]
                    ranked = sorted(zip(sims, self._tfidf_docs), reverse=True, key=lambda x: x[0])
                    results: List[tuple[str, str]] = []
                    total_chars = 0
                    for sim, (doc_id, chunk) in ranked[: max(30, top_k*6)]:
                        if sim <= 0:
                            continue
                        excerpt = chunk[:1500]
                        results.append((doc_id, excerpt))
                        total_chars += len(excerpt)
                        if len(results) >= top_k or total_chars > self.retrieval_chars:
                            break
                    if results:
                        return results
                except Exception:
                    # Fallback to light mode if similarity fails
                    self.rag_mode = 'light'
        # Light mode fallback or chosen
        docs = self._collect_workspace_texts()
        scored: List[tuple[float, str, str]] = []
        for path, content in docs:
            score = self._score_snippet(user_request, content[:40_000])
            if score > 0:
                scored.append((score, path, content))
        scored.sort(reverse=True, key=lambda x: x[0])
        results: List[tuple[str, str]] = []
        total_chars = 0
        for score, path, content in scored[: top_k * 3]:
            if total_chars >= self.retrieval_chars:
                break
            excerpt = content[:2000]
            results.append((path, excerpt))
            total_chars += len(excerpt)
            if len(results) >= top_k:
                break
        return results

    def _build_prompt(self, system_prompt: str, user_request: str) -> str:
        """Construct consolidated prompt with limited history and retrieved context."""
        # Compress history: keep last N user/assistant exchanges
        history_segments: List[str] = []
        trimmed_history = self._history[-self.max_history:]
        for h in trimmed_history:
            role = h.get('role')
            content = h.get('content', '')
            history_segments.append(f"[{role.upper()}]\n{content}")
        history_block = '\n\n'.join(history_segments)

        retrieval_block = ''
        retrieved = self._retrieve(user_request, top_k=4)
        if retrieved:
            formatted = []
            for path, txt in retrieved:
                formatted.append(f"<FILE path=\"{path}\">\n{txt}\n</FILE>")
            retrieval_block = "Retrieved Relevant File Excerpts:\n" + '\n'.join(formatted)

        prompt_parts = [system_prompt]
        if history_block:
            prompt_parts.append("Recent History:\n" + history_block)
        if retrieval_block:
            prompt_parts.append(retrieval_block)
        prompt_parts.append("Current User Request:\n" + user_request)
        return '\n\n'.join(prompt_parts)

    # ===========================
    # Low-level model interaction
    # ===========================
    def _generate(self, conversation_context: str) -> str:
        """Generate assistant response using current conversation context.

        We send the entire accumulated context as the user message. Simpler than
        maintaining role-separated history and adequate for iterative tool use.
        """
        try:
            trimmed_context, truncated = self._trim_context(conversation_context)
            completion = self._client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "You are a senior software engineer AI agent. Be concise, deterministic in tool invocation, and follow instructions strictly. If context note says TRUNCATED, ask for any missing critical info before acting."},
                    {"role": "user", "content": trimmed_context},
                ],
                temperature=0.2,
                max_tokens=900,
            )
            return completion.choices[0].message.content or ""
        except Exception as e:
            # Capture 413 specific errors and attempt fallback
            msg = str(e)
            if '413' in msg or 'rate_limit_exceeded' in msg or 'Request too large' in msg:
                # Try smaller model if available
                fallback_order = [
                    "llama-3.1-8b-instant",
                    "deepseek-r1-distill-llama-70b",
                    "qwen/qwen3-32b",
                ]
                for fb in fallback_order:
                    if fb == self.model_name:
                        continue
                    try:
                        print(f"⚠️  Switching model to fallback due to 413: {fb}")
                        self.model_name = fb
                        trimmed_context, _ = self._trim_context(conversation_context, aggressive=True)
                        completion = self._client.chat.completions.create(
                            model=self.model_name,
                            messages=[
                                {"role": "system", "content": "You are a senior software engineer AI agent. Context may be truncated; ask clarifying questions if needed."},
                                {"role": "user", "content": trimmed_context},
                            ],
                            temperature=0.2,
                            max_tokens=750,
                        )
                        return completion.choices[0].message.content or ""
                    except Exception:
                        continue
                return f"ERROR: Model generation failed after fallbacks: {e}"
            return f"ERROR: Model generation failed: {e}"        

    # ===========================
    # Context management
    # ===========================
    def _estimate_tokens(self, text: str) -> int:
        """Heuristic token estimator (blend of char and word counts)."""
        if not text:
            return 0
        words = text.split()
        char_est = len(text) / 3.5  # 3.5 chars per token (slightly smaller)
        # Add 10% overhead for formatting
        est = max(len(words), int(char_est)) * 1.10
        return int(est)

    def _trim_context(self, context: str, aggressive: bool = False) -> tuple[str, bool]:
        """Trim conversation context to fit within input budget.

        We apply a soft limit (input_budget) and if exceeded, remove oldest
        sections separated by two newlines. If aggressive, use a smaller budget.
        Returns (trimmed_context, was_truncated).
        """
        input_budget = 9000 if not aggressive else 6000  # Approx token budget
        est = self._estimate_tokens(context)
        if est <= input_budget:
            return context, False
        parts = context.split("\n\n")
        # Keep the tail until within budget
        kept: List[str] = []
        running = 0
        for segment in reversed(parts):
            seg_tokens = self._estimate_tokens(segment)
            if running + seg_tokens > input_budget:
                break
            kept.append(segment)
            running += seg_tokens
        kept.reverse()
        trimmed = "\n\n".join(kept)
        note = "[CONTEXT TRUNCATED – earlier history removed to fit token budget]\n\n" + trimmed
        return note, True

    # ===========================
    # Model selection utilities
    # ===========================
    def _select_model(self) -> str:
        """Select an available Groq model based on preference order.

        Strategy:
        1. Attempt to list available models (low cost) and pick first matching preference.
        2. If listing is unsupported/fails, fall back to probe completions.
        3. Provide rich error context if all fail.
        """
        preferred = [
            "llama-3.3-70b-versatile",   # High quality general model
            "llama-3.1-8b-instant",      # Faster, cheaper
            "deepseek-r1-distill-llama-70b",  # Reasoning capable
            "qwen/qwen3-32b",            # Alternative large model
        ]
        available: List[str] = []
        errors: List[str] = []
        # Step 1: Try listing
        try:
            listing = self._client.models.list()
            # The SDK returns an object with .data (list of models) typically
            if hasattr(listing, 'data'):
                for m in listing.data:  # type: ignore
                    mid = getattr(m, 'id', None)
                    if mid:
                        available.append(mid)
        except Exception as e:
            errors.append(f"List models failed: {e}")

        # If we have a list, pick first preferred present
        for m in preferred:
            if m in available:
                print(f"✅ Using Groq model (listed): {m}")
                return m

        # Step 2: Probe each preferred model (only those not in listing or listing failed)
        for m in preferred:
            try:
                _ = self._client.chat.completions.create(
                    model=m,
                    messages=[{"role": "system", "content": "probe"}, {"role": "user", "content": "ping"}],
                    max_tokens=1,
                    temperature=0
                )
                print(f"✅ Using Groq model (probed): {m}")
                return m
            except Exception as e:
                errors.append(f"Probe {m} failed: {e}")

        # Step 3: Fail with diagnostics
        diagnostic = "; ".join(errors[-4:])  # last few errors
        raise RuntimeError(f"Failed to initialize any Groq model. Tried: {preferred}. Errors: {diagnostic}")
        
    def import_file(self, source_path: str, target_name: str = None) -> str:
        """
        Import any file into the workspace.
        
        Args:
            source_path: Path to the source file
            target_name: Optional new name for the file in workspace
        
        Returns:
            Status message
        """
        try:
            source = Path(source_path)
            if not source.exists():
                return f"❌ Source file {source_path} does not exist"
            
            # Determine target filename
            if target_name:
                target = self.workspace / target_name
            else:
                target = self.workspace / source.name
            
            # Copy the file
            shutil.copy2(source, target)
            self._tfidf_dirty = True  # mark index for rebuild
            return f"✅ Successfully imported {source.name} to workspace as {target.name}"
            
        except Exception as e:
            return f"❌ Error importing file: {e}"
    
    def _resolve_path(self, path_str: str) -> Path:
        """Return a Path object.

        If an absolute path is provided, it's used directly (enabling working on
        files outside the workspace). Otherwise it's resolved relative to the
        internal workspace.
        """
        p = Path(path_str)
        return p if p.is_absolute() else (self.workspace / p)

    def read_file(self, file_path: str) -> str:
        """Read a file (supports absolute or workspace-relative paths)."""
        try:
            full_path = self._resolve_path(file_path)
            if not full_path.exists():
                return f"❌ File {file_path} does not exist"

            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()

            file_extension = full_path.suffix.lower()
            display_name = str(full_path) if full_path.is_absolute() else file_path
            if file_extension == '.py':
                return f"📄 Content of {display_name}:\n```python\n{content}\n```"
            elif file_extension in ['.txt', '.md', '.json', '.yaml', '.yml']:
                return f"📄 Content of {display_name}:\n```\n{content}\n```"
            else:
                return f"📄 Content of {display_name}:\n{content}"
        except Exception as e:
            return f"❌ Error reading {file_path}: {e}"
    
    def write_file(self, file_path: str, content: str) -> str:
        """Write content to a file (absolute or workspace-relative)."""
        try:
            full_path = self._resolve_path(file_path)
            full_path.parent.mkdir(parents=True, exist_ok=True)
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            if full_path.exists():
                size = full_path.stat().st_size
                display_name = str(full_path) if full_path.is_absolute() else file_path
                # Mark TF-IDF index dirty for future retrieval rebuild
                self._tfidf_dirty = True
                return f"✅ Successfully wrote to {display_name} ({size} bytes)"
            return f"❌ File {file_path} was not created"
        except Exception as e:
            return f"❌ Error writing {file_path}: {e}"
    
    def list_files(self, pattern: str = "*") -> str:
        """List files in the workspace, optionally filtered by pattern"""
        try:
            files = []
            for item in self.workspace.glob(pattern):
                if item.is_file():
                    rel_path = item.relative_to(self.workspace)
                    size = item.stat().st_size
                    files.append(f"📄 {rel_path} ({size} bytes)")
            
            if not files:
                return f"📁 No files found matching '{pattern}'"
            
            return f"📁 Files in workspace (pattern: {pattern}):\n" + "\n".join(files)
        except Exception as e:
            return f"❌ Error listing files: {e}"
    
    def run_code(self, file_path: str, args: str = "") -> str:
        """Execute a file (supports absolute paths) and return the output."""
        try:
            full_path = self._resolve_path(file_path)
            if not full_path.exists():
                return f"❌ File {file_path} does not exist"

            display_name = str(full_path) if full_path.is_absolute() else file_path
            print(f"🏃 Running {display_name} {args}...")

            file_extension = full_path.suffix.lower()
            if file_extension == '.py':
                cmd = [sys.executable, str(full_path)]
            elif file_extension in ['.js', '.mjs']:
                cmd = ['node', str(full_path)]
            elif file_extension == '.sh':
                cmd = ['bash', str(full_path)]
            else:
                return f"❌ Don't know how to execute {file_extension} files"

            if args:
                cmd.extend(args.split())

            # Use file's parent directory as cwd for absolute paths, else workspace
            cwd_dir = full_path.parent if full_path.is_absolute() else self.workspace
            result = subprocess.run(
                cmd,
                cwd=cwd_dir,
                capture_output=True,
                text=True,
                timeout=30
            )
            output = f"🔧 Execution Results for {display_name}:\nExit code: {result.returncode}\n"
            if result.stdout:
                output += f"\n📤 STDOUT:\n{result.stdout}"
            if result.stderr:
                output += f"\n🚨 STDERR:\n{result.stderr}"
            return output
        except subprocess.TimeoutExpired:
            return "⏰ Code execution timed out (30 seconds)"
        except FileNotFoundError as e:
            return f"❌ Required interpreter not found: {e}"
        except Exception as e:
            return f"❌ Error running {file_path}: {e}"
    
    def backup_file(self, file_path: str) -> str:
        """Create a backup of a file (absolute or relative)."""
        try:
            full_path = self._resolve_path(file_path)
            if not full_path.exists():
                return f"❌ File {file_path} does not exist"
            backup_path = full_path.with_suffix(full_path.suffix + '.backup')
            shutil.copy2(full_path, backup_path)
            display_name = str(full_path) if full_path.is_absolute() else file_path
            return f"✅ Created backup: {display_name}.backup"
        except Exception as e:
            return f"❌ Error creating backup: {e}"
    
    def restore_backup(self, file_path: str) -> str:
        """Restore a file from its backup."""
        try:
            full_path = self._resolve_path(file_path)
            backup_path = full_path.with_suffix(full_path.suffix + '.backup')
            if not backup_path.exists():
                return f"❌ No backup found for {file_path}"
            shutil.copy2(backup_path, full_path)
            display_name = str(full_path) if full_path.is_absolute() else file_path
            return f"✅ Restored {display_name} from backup"
        except Exception as e:
            return f"❌ Error restoring backup: {e}"
    
    def parse_and_execute_tools(self, response_text: str) -> list:
        """Parse the AI response for tool calls and execute them"""
        results = []
        
        if self.verbose:
            print(f"🔍 DEBUG: Parsing response for tools...")
            print(f"Response text preview: {response_text[:200]}...")
        
        # Enhanced tool patterns including new functions
        patterns = [
            # File operations
            (r'TOOL:\s*list_files\(\)', lambda: self.list_files()),
            (r'TOOL:\s*list_files\([\'"]([^\'"]+)[\'"]\)', lambda m: self.list_files(m.group(1))),
            (r'TOOL:\s*read_file\([\'"]([^\'"]+)[\'"]\)', lambda m: self.read_file(m.group(1))),
            (r'TOOL:\s*run_code\([\'"]([^\'"]+)[\'"]\)', lambda m: self.run_code(m.group(1))),
            (r'TOOL:\s*run_code\([\'"]([^\'"]+)[\'"],\s*[\'"]([^\'"]+)[\'"]\)', 
             lambda m: self.run_code(m.group(1), m.group(2))),
            (r'TOOL:\s*backup_file\([\'"]([^\'"]+)[\'"]\)', lambda m: self.backup_file(m.group(1))),
            (r'TOOL:\s*restore_backup\([\'"]([^\'"]+)[\'"]\)', lambda m: self.restore_backup(m.group(1))),
        ]
        
        for pattern, func in patterns:
            matches = list(re.finditer(pattern, response_text))
            if self.verbose:
                print(f"🔍 DEBUG: Pattern '{pattern}' found {len(matches)} matches")
            for match in matches:
                try:
                    if match.groups():  # Has capture groups
                        result = func(match)
                        tool_search = re.search(r'(\w+)\(', pattern)
                        tool_name = tool_search.group(1) if tool_search else 'unknown_tool'
                        results.append((tool_name, match.group(0), result))
                    else:  # No capture groups
                        result = func()
                        results.append(('list_files', 'list_files()', result))
                except Exception as e:
                    results.append(('error', match.group(0), f"❌ Error: {e}"))
        
        # FIXED: Handle write_file with multiline content - improved patterns
        write_patterns = [
            # Pattern 1: TOOL: write_file("file", """content""")
            r'TOOL:\s*write_file\([\'"]([^\'"]+)[\'"],\s*[\'\"]{3}(.*?)[\'\"]{3}\)',
            # Pattern 2: write_file("file", """content""") without TOOL:
            r'(?<!\w)write_file\([\'"]([^\'"]+)[\'"],\s*[\'\"]{3}(.*?)[\'\"]{3}\)',
            # Pattern 3: TOOL: write_file("file", "content") single line
            r'TOOL:\s*write_file\([\'"]([^\'"]+)[\'"],\s*[\'"]([^\'"]*)[\'"](?!\s*,)',
            # Pattern 4: Looking for the actual format used by Gemini
            r'write_file\([\'"]([^\'"]+)[\'"],\s*[\'\"]{3}\s*(.*?)\s*[\'\"]{3}\)'
        ]
        
        for i, pattern in enumerate(write_patterns):
            matches = re.findall(pattern, response_text, re.DOTALL)
            if self.verbose:
                print(f"🔍 DEBUG: Write pattern {i+1} '{pattern[:50]}...' found {len(matches)} matches")
            for file_path, content in matches:
                if self.verbose:
                    print(f"🔧 DEBUG: Executing write_file for '{file_path}' with {len(content)} characters")
                result = self.write_file(file_path, content.strip())
                results.append(('write_file', f'write_file("{file_path}", ...)', result))
        
        if self.verbose:
            print(f"🔍 DEBUG: Total tools found: {len(results)}")
        return results
    
    def solve_any_problem(self, user_request: str, target_files: list = None, max_iterations: int = 15):
        """
        Solve any user-requested problem with their files.
        
        Args:
            user_request: What the user wants you to do
            target_files: List of files to work with (None = work with all files)
            max_iterations: Maximum number of AI iterations
        """
        print(f"🚀 Starting problem-solving session...")
        print(f"📝 User Request: {user_request}\n")
        
        # Build context about available files
        file_context = ""
        if target_files:
            file_context = f"Focus on these files: {', '.join(target_files)}\n"
        
        system_prompt = f"""You are an expert code assistant with access to these tools:

AVAILABLE TOOLS:
- TOOL: list_files() → List all files in workspace
- TOOL: list_files("*.py") → List files matching pattern
- TOOL: read_file("filename") → Read a specific file  
- TOOL: run_code("filename") → Execute a file
- TOOL: run_code("filename", "arg1 arg2") → Execute with arguments
- TOOL: write_file("filename", '''content''') → Write/update a file (use triple quotes for multiline)
- TOOL: backup_file("filename") → Create backup before modifying
- TOOL: restore_backup("filename") → Restore from backup

CRITICAL INSTRUCTIONS:
1. Use the EXACT format: TOOL: function_name()
2. For write_file, use triple quotes for multiline content: TOOL: write_file("file.py", '''content here''')
3. Use ONE tool per response - wait for results before next tool
4. Always backup important files before modifying them
5. When you complete the user's request, end with: "TASK COMPLETED: [explanation]"
6. If you need clarification, ask specific questions

WORKFLOW SUGGESTIONS:
1. List files to see what's available
2. Read relevant files to understand the code
3. Run files to see current behavior
4. Create backups before making changes
5. Implement requested changes
6. Test your changes
7. Declare "TASK COMPLETED"

{file_context}
User Request: {user_request}

Start by exploring the workspace to understand what files are available."""

        # Reset per-session history
        self._history.clear()

        for iteration in range(max_iterations):
            print(f"\n{'='*60}")
            print(f"🔄 ITERATION {iteration + 1}")
            print(f"{'='*60}")
            
            try:
                # Get AI response
                # Rebuild dynamic prompt with RAG + bounded history
                dynamic_prompt = self._build_prompt(system_prompt, user_request)
                response_text = self._generate(dynamic_prompt)
                
                print(f"\n🤖 AI Agent says:")
                print("-" * 40)
                print(response_text)
                
                # Check if task is completed
                if "TASK COMPLETED:" in response_text:
                    print(f"\n🎉 SUCCESS! Agent has completed the task!")
                    explanation = response_text.split("TASK COMPLETED:")[1].strip()
                    print(f"📋 Explanation: {explanation}")
                    return True
                
                # Execute any tool calls
                tool_results = self.parse_and_execute_tools(response_text)
                
                if tool_results:
                    print(f"\n🔧 Executing {len(tool_results)} tool(s):")
                    print("-" * 40)
                    
                    # Show and execute each tool
                    for tool_name, call, result in tool_results:
                        print(f"\n▶️  {call}")
                        print(result)
                    
                    # Add results to conversation context
                    # Append to structured history
                    self._history.append({"role": "assistant", "content": response_text})
                    for tool_name, call, result in tool_results:
                        self._history.append({"role": "tool", "content": f"{call}\n{result}"})
                    # Add a guidance user turn to encourage next tool
                    self._history.append({"role": "user", "content": "Continue with next step (ONE tool)."})
                    
                else:
                    # No tools used - ask for next action
                    self._history.append({"role": "assistant", "content": response_text})
                    follow_up = (
                        "If the task is truly complete, respond with 'TASK COMPLETED: [explanation]'. "
                        "Otherwise, continue working – use ONE tool."
                    ) if any(phrase in response_text.lower() for phrase in ["done", "completed", "finished", "ready"]) else "What's your next step? Use ONE tool."
                    self._history.append({"role": "user", "content": follow_up})
                
            except Exception as e:
                print(f"❌ Error in iteration {iteration + 1}: {e}")
                import traceback
                print(f"Full error: {traceback.format_exc()}")
                break
        
        print(f"\n⚠️  Reached maximum iterations ({max_iterations}) - Agent may need more time")
        return False


def interactive_session():
    """Run an interactive session with the enhanced editor (Groq edition)."""
    print("🎯 Enhanced Agentic Code Editor (Groq)")
    print("=" * 50)
    # Ensure .env is loaded BEFORE prompting user
    try:
        load_dotenv()
    except Exception:
        pass

    existing_key = os.environ.get("GROQ_API_KEY")
    if existing_key:
        print("🔐 Detected GROQ_API_KEY in environment (.env). Press Enter to use it.")
    else:
        print("ℹ️  No GROQ_API_KEY detected yet. If you created a .env file, ensure it is in the current directory and named exactly '.env'.")

    api_key_input = input("Enter your Groq API key (leave blank to use detected env key): ").strip()
    api_key = api_key_input or existing_key
    if not api_key:
        print("❌ No API key provided and GROQ_API_KEY not set. To fix: create a .env file with a line\nGROQ_API_KEY=sk_...\nThen re-run.")
        return

    try:
        editor = EnhancedAgenticEditor(api_key)
    except Exception as e:
        print(f"❌ Failed to initialize editor: {e}")
        return

    print(f"\n📁 Current workspace: {editor.workspace}")
    print(editor.list_files())

    print("\n✅ Editor ready! You can now:")
    print("1. 'import' - Import files into the workspace")
    print("2. 'solve' - Ask the AI to solve any coding problem")
    print("3. 'list' - Show files in workspace")
    print("4. 'quit' - Exit")
    print("\n💡 You may also reference ABSOLUTE paths in read/write/run without importing.")

    while True:
        print("\n" + "="*50)
        action = input("What would you like to do? (import/solve/list/quit): ").strip().lower()
        
        if action == 'quit':
            break
        elif action == 'list':
            result = editor.list_files()
            print(result)
        elif action == 'import':
            print("\n💡 Tips for file paths:")
            print("  - Don't use quotes around the path")
            print("  - Use forward slashes or double backslashes")
            print("  - Example: C:/Users/asus/file.py")
            print("  - Or: C:\\\\Users\\\\asus\\\\file.py")
            
            file_path = input("\nEnter path to file to import: ").strip()
            # Remove quotes if user added them
            file_path = file_path.strip('"\'')
            
            if file_path:
                # Check if file exists before trying to import
                from pathlib import Path
                if Path(file_path).exists():
                    result = editor.import_file(file_path)
                    print(result)
                else:
                    print(f"❌ File not found: {file_path}")
                    print("💡 Make sure the path is correct and the file exists")
                    # Suggest similar paths if possible
                    try:
                        parent_dir = Path(file_path).parent
                        if parent_dir.exists():
                            print(f"📂 Files in {parent_dir}:")
                            for f in parent_dir.iterdir():
                                if f.is_file():
                                    print(f"  {f.name}")
                    except:
                        pass
        elif action == 'solve':
            # Show available files first
            print(f"\n📁 Available files in workspace:")
            workspace_files = editor.list_files()
            print(workspace_files)
            
            request = input("\nDescribe what you want the AI to do: ").strip()
            if request:
                # Ask if they want to focus on specific files
                focus_files = input("Focus on specific files? (comma-separated names, or press Enter for all): ").strip()
                target_files = None
                if focus_files:
                    target_files = [f.strip() for f in focus_files.split(',')]
                
                print(f"\n🚀 Starting work on: {request}")
                success = editor.solve_any_problem(request, target_files)
                if success:
                    print("\n🎊 Task completed successfully!")
                else:
                    print("\n⚠️  Task may need more time or clarification")
        else:
            print("❌ Invalid action. Valid options are:")
            print("  - import (import a file)")
            print("  - solve (ask AI to solve a problem)")
            print("  - list (show workspace files)")
            print("  - quit (exit program)")


if __name__ == "__main__":
    interactive_session()