import requests, json, os, sys, uuid, glob
from typing import Dict, Any, List
from config import OLLAMA_URL, DEFAULT_MODEL, MODEL_OPTIONS, SYSTEM_PROMPT
from tools import execute_tool, get_available_tools
from rag import get_rag_engine
from agent_memory import AgentMemorySystem

# -----------------------------
# Memory classification
# -----------------------------
def classify_message(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ["error", "exception", "traceback"]):
        return "errors"
    if any(w in t for w in ["project", "build", "feature"]):
        return "projects"
    if any(w in t for w in ["prefer", "favorite", "i like"]):
        return "preferences"
    if any(w in t for w in ["fix", "help", "debug"]):
        return "technical"
    return "general"


def cleanup_old_memory_files(session_id: str):
    for p in glob.glob("chat_history_*.json"):
        if session_id not in p:
            try:
                os.remove(p)
            except:
                pass


# -----------------------------
# Chat Agent
# -----------------------------
class ChatAgent:
    def __init__(
        self,
        model=None,
        ollama_url=None,
        enable_memory=True,
        enable_rag=True,
    ):
        self.session_id = str(uuid.uuid4())
        cleanup_old_memory_files(self.session_id)

        self.model = model or DEFAULT_MODEL
        self.ollama_url = ollama_url or OLLAMA_URL
        self.enable_memory = enable_memory
        self.enable_rag = enable_rag

        self.model_params = MODEL_OPTIONS.get(
            self.model, {"temperature": 0.7, "top_p": 0.9, "top_k": 40}
        )

        self.agent_memory = AgentMemorySystem(enable_vector_memory=True) if enable_memory else None

        if self.agent_memory:
            self.agent_memory.load()

        # Disable RAG by default; Ollama model does the real work.
        self.rag = get_rag_engine() if enable_rag else None

        self._check_connection()
        if self.agent_memory:
            self._check_chroma()

    # -----------------------------
    # Ollama connection
    # -----------------------------
    def _check_connection(self):
        # 1) Basic health: can we reach /api/tags?
        try:
            r = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if r.status_code != 200:
                print(f"⚠ Ollama returned {r.status_code} from /api/tags")
                return
            models = [m["name"].split(":")[0] for m in r.json().get("models", [])]
            print(f"✓ Connected to Ollama (/api/tags). Models: {models}")

            if self.model not in models and models:
                print(f"⚠ Model '{self.model}' not found. Using '{models[0]}'")
                self.model = models[0]
                self.model_params = MODEL_OPTIONS.get(self.model, self.model_params)

        except Exception as e:
            print(f"✗ Cannot connect to Ollama (/api/tags): {e}")
            sys.exit(1)

        # 2) Generation smoke test: does /api/generate work?
        # This distinguishes "server reachable" from "model inference hangs/timeouts".
        try:
            smoke_payload = {
                "model": self.model,
                "prompt": "ping",
                "stream": False,
                "num_predict": 8,
                **{k: v for k, v in self.model_params.items() if k in ["temperature", "top_p", "top_k"]},
            }
            r2 = requests.post(
                f"{self.ollama_url}/api/generate",
                json=smoke_payload,
                timeout=30,
            )
            r2.raise_for_status()
            out = (r2.json().get("response", "") or "").strip()
            if out:
                preview = out[:60].replace("\n", " ")
                print(f"✓ Ollama generate smoke test OK. Response preview: {preview}")
            else:
                print("⚠ Ollama generate smoke test returned empty response.")
        except requests.exceptions.Timeout:
            print("✗ Ollama generate smoke test timed out (30s). Inference may be stuck or model is loading.")
            sys.exit(1)
        except Exception as e:
            print(f"✗ Ollama generate smoke test failed: {e}")
            sys.exit(1)

    # -----------------------------
    # Chroma health check
    # -----------------------------
    def _check_chroma(self):
        try:
            client = getattr(self.agent_memory.vector, "client", None)
            if not client:
                print("⚠ Chroma not initialized (vector memory disabled).")
                return
            _ = client.list_collections()
            print("✓ Connected to ChromaDB")
        except Exception as e:
            print(f"✗ Cannot connect to ChromaDB: {e}")
            print("  Make sure the Chroma container is running.")

    # -----------------------------
    # Message building
    # -----------------------------
    def _build_messages(self, user_input: str):
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]

        if self.agent_memory:
            summary = self.agent_memory.get_long_term_summary()
            if summary.strip():
                msgs.append({"role": "system", "content": f"Summary:\n{summary}"})

            short = self.agent_memory.get_short_term_messages()
            max_short_turns = 3
            for m in short[-max_short_turns:]:
                msgs.append(m)

            try:
                hits = self.agent_memory.query_vector_memory(user_input, n=3)
                if hits:
                    joined = "\n".join(hits)
                    msgs.append({"role": "system", "content": f"Relevant past memory:\n{joined}"})
            except Exception as e:
                print(f"Vector memory error: {e}")

        if self.rag and self.enable_rag:
            ctx = self.rag.get_context_for_query(user_input)
            if ctx.strip():
                msgs.append({"role": "system", "content": f"RAG:\n{ctx}"})

        msgs.append({"role": "user", "content": user_input})
        return msgs

    # -----------------------------
    # Tool loop
    # -----------------------------
    def _parse_tool_call(self, text: str):
        if not text:
            return None

        try:
            t = text.strip()
            if t.startswith("{") and t.endswith("}"):
                data = json.loads(t)
                if isinstance(data, dict) and "tool" in data:
                    return data
        except:
            pass

        try:
            t = text.strip()
            start = t.find("{")
            end = t.rfind("}")
            if start != -1 and end != -1 and end > start:
                candidate = t[start : end + 1]
                data = json.loads(candidate)
                if isinstance(data, dict) and "tool" in data:
                    return data
        except:
            pass

        return None

    def _execute_tool_loop(self, messages):
        for _ in range(5):
            resp = self._call_ollama(messages)

            if self.agent_memory:
                self.agent_memory.add_message("assistant", resp)

            call = self._parse_tool_call(resp)
            if not call:
                return resp

            tool, args = call["tool"], call.get("args", {})
            print(f"🔧 Tool: {tool} | Args: {args}")

            result = execute_tool(tool, args)
            print(f"   Result: {result[:120]}...")

            messages.append({"role": "assistant", "content": json.dumps(call)})
            messages.append({"role": "system", "content": f"Tool result:\n{result}"})

            if self.agent_memory:
                self.agent_memory.add_semantic_memory(result, {"tool": tool})

        return "Tool loop limit reached."

    # -----------------------------
    # Ollama call
    # -----------------------------
    def _call_ollama(self, messages):
        prompt = "\n".join(f"{m['role']}: {m['content']}" for m in messages) + "\nassistant:"

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "num_predict": 256,
            **self.model_params,
        }

        r = requests.post(
            f"{self.ollama_url}/api/generate",
            json=payload,
            timeout=120,
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()

    # -----------------------------
    # Chat
    # -----------------------------
    def chat(self, user_input: str):
        if self.agent_memory:
            self.agent_memory.add_message("user", user_input)
            cat = classify_message(user_input)
            self.agent_memory.update_long_term_summary(user_input, cat)
            self.agent_memory.save()

        msgs = self._build_messages(user_input)
        resp = self._execute_tool_loop(msgs)

        if self.agent_memory:
            self.agent_memory.add_message("assistant", resp)
            self.agent_memory.save()

        return resp

    # -----------------------------
    # RAG helpers
    # -----------------------------
    def ingest_documents(self, path: str):
        if not self.rag:
            return "RAG disabled"
        if os.path.isfile(path):
            return self.rag.ingest_file(path)
        if os.path.isdir(path):
            return self.rag.ingest_directory(path)
        return f"Path not found: {path}"

    def search_documents(self, q: str):
        return self.rag.search(q) if self.rag else "RAG disabled"

    def rag_clear(self):
        return self.rag.clear_documents() if self.rag else "RAG disabled"

    def rag_stats(self):
        return self.rag.debug_stats() if self.rag else "RAG disabled"

    def rag_debug(self, q: str):
        return self.rag.debug_search(q) if self.rag else "RAG disabled"

    def rag_import(self, path: str):
        if not self.rag:
            return "RAG disabled"
        if os.path.isfile(path):
            return self.rag.ingest_file(path)
        if os.path.isdir(path):
            return self.rag.ingest_directory(path)
        return f"Path not found: {path}"

    def rag_export(self, path: str):
        if not self.rag:
            return "RAG disabled"
        src = self.rag.document_store.persist_path
        if not os.path.exists(src):
            return "No RAG store to export."
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
            with open(src, "r", encoding="utf-8") as f_in, open(path, "w", encoding="utf-8") as f_out:
                f_out.write(f_in.read())
            return f"RAG store exported to {path}"
        except Exception as e:
            return f"Error exporting RAG store: {e}"

    # -----------------------------
    # Vector memory helpers
    # -----------------------------
    def vector_clear(self):
        if not self.agent_memory:
            return "Memory disabled"
        try:
            self.agent_memory.vector.collection.delete(where={})
            return "Vector memory cleared."
        except Exception as e:
            return f"Error clearing vector memory: {e}"

    def vector_stats(self):
        if not self.agent_memory:
            return "Memory disabled"
        try:
            count = self.agent_memory.vector.collection.count()
            return f"Vector memory entries: {count}"
        except Exception as e:
            return f"Error getting vector stats: {e}"

    # -----------------------------
    # Memory helpers
    # -----------------------------
    def get_status(self):
        s = {
            "session_id": self.session_id,
            "model": self.model,
            "memory_enabled": self.enable_memory,
            "rag_enabled": self.enable_rag,
        }
        if self.agent_memory:
            s["memory_summary"] = self.agent_memory.get_long_term_summary()
            s["recent_message_count"] = len(self.agent_memory.get_short_term_messages())
        if self.rag:
            s["documents_ingested"] = len(self.rag.document_store.documents)
        return json.dumps(s, indent=2)

    def clear_memory(self):
        if not self.agent_memory:
            return "Memory disabled"
        self.agent_memory = AgentMemorySystem()
        self.agent_memory.load()
        try:
            self.agent_memory.vector.collection.delete(where={})
        except:
            pass
        return "Memory cleared"

    def memory_export(self, path: str):
        if not self.agent_memory:
            return "Memory disabled"
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
            self.agent_memory.save(path)
            return f"Memory exported to {path}"
        except Exception as e:
            return f"Error exporting memory: {e}"

    def memory_import(self, path: str):
        if not self.agent_memory:
            return "Memory disabled"
        if not os.path.exists(path):
            return f"Memory file not found: {path}"
        try:
            self.agent_memory.load(path)
            return f"Memory imported from {path}"
        except Exception as e:
            return f"Error importing memory: {e}"

    def memory_reset_all(self):
        self.agent_memory = AgentMemorySystem()
        self.agent_memory.load()
        try:
            self.agent_memory.vector.collection.delete(where={})
        except:
            pass
        return "All memory reset (summary + short-term + vector)."


# -----------------------------
# CLI
# -----------------------------

def print_help():
    print(
        """
Commands:
  /help
  /status
  /clear
  /tools
  /ingest <path>
  /search <query>
  /rag_clear
  /rag_stats
  /rag_debug <query>
  /rag_import <file_or_dir>
  /rag_export <path>
  /vector_search <query>
  /vector_clear
  /vector_stats
  /vector_ingest <path>
  /memory_debug
  /memory_export <path>
  /memory_import <path>
  /memory_reset_all
  /model <name>
  /memory
  /memory <category>
  /memory categories
  /forget <category>
  /quit
"""
    )


def main():
    print("=== Enhanced Chat Agent ===")
    agent = ChatAgent(model=DEFAULT_MODEL, enable_memory=True, enable_rag=False)

    def vector_ingest(path: str):
        if not agent.agent_memory:
            return "Memory disabled"
        if not os.path.exists(path):
            return f"Path not found: {path}"

        def ingest_file(fp: str) -> str:
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    content = f.read()
                agent.agent_memory.update_long_term_summary(content, "projects")
                return "1"
            except Exception:
                return "0"

        if os.path.isfile(path):
            r = ingest_file(path)
            return "Vector ingested." if r == "1" else "Error ingesting file."

        exts = [".txt", ".md", ".py", ".json", ".yaml", ".yml", ".csv"]
        count = 0
        for root, _, files in os.walk(path):
            for file in files:
                if any(file.endswith(ext) for ext in exts):
                    fp = os.path.join(root, file)
                    if ingest_file(fp) == "1":
                        count += 1

        agent.agent_memory.save()
        return f"Vector ingested {count} files into category 'projects'."

    print_help()

    while True:
        try:
            msg = input("You: ").strip()
            if not msg:
                continue

            if msg.startswith("/"):
                cmd, *rest = msg.split(" ", 1)
                arg = rest[0] if rest else None

                if cmd in ["/quit", "/exit"]:
                    break

                if cmd == "/help":
                    print_help()
                elif cmd == "/status":
                    print(agent.get_status())
                elif cmd == "/clear":
                    print(agent.clear_memory())
                elif cmd == "/tools":
                    print(get_available_tools())
                elif cmd == "/ingest":
                    print(agent.ingest_documents(arg))
                elif cmd == "/search":
                    print(agent.search_documents(arg))
                elif cmd == "/rag_clear":
                    print(agent.rag_clear())
                elif cmd == "/rag_stats":
                    print(agent.rag_stats())
                elif cmd == "/rag_debug":
                    print(agent.rag_debug(arg))
                elif cmd == "/rag_import":
                    print(agent.rag_import(arg))
                elif cmd == "/rag_export":
                    print(agent.rag_export(arg))
                elif cmd == "/vector_search":
                    hits = agent.agent_memory.query_vector_memory(arg, n=5)
                    print("\n".join(hits) if hits else "No vector memory hits.")
                elif cmd == "/vector_clear":
                    print(agent.vector_clear())
                elif cmd == "/vector_stats":
                    print(agent.vector_stats())
                elif cmd == "/vector_ingest":
                    print(vector_ingest(arg))
                elif cmd == "/memory_debug":
                    print("Short-term messages:")
                    for m in agent.agent_memory.get_short_term_messages():
                        print(f"- {m['role']}: {m['content']}")
                    print("\nLong-term summary:")
                    print(agent.agent_memory.get_long_term_summary())
                elif cmd == "/memory_export":
                    print(agent.memory_export(arg))
                elif cmd == "/memory_import":
                    print(agent.memory_import(arg))
                elif cmd == "/memory_reset_all":
                    print(agent.memory_reset_all())
                elif cmd == "/model":
                    agent.model = arg
                    agent.model_params = MODEL_OPTIONS.get(arg, agent.model_params)
                    print(f"Model switched to {arg}")
                elif cmd == "/memory" and not arg:
                    print(agent.agent_memory.get_long_term_summary())
                elif cmd == "/memory" and arg == "categories":
                    for c, t in agent.agent_memory.long_term.categories.items():
                        print(f"{c}: {len(t)} chars")
                elif cmd == "/memory":
                    print(agent.agent_memory.get_long_term_summary(arg))
                elif cmd == "/forget":
                    if arg in agent.agent_memory.long_term.categories:
                        agent.agent_memory.long_term.categories[arg] = ""
                        agent.agent_memory.save()
                        print(f"Cleared {arg}")
                    else:
                        print("Unknown category")
                else:
                    print("Unknown command")

                continue

            print("Agent:", agent.chat(msg))

        except KeyboardInterrupt:
            break
        except Exception as e:
            print("Error:", e)


if __name__ == "__main__":
    main()

