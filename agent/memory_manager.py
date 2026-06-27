import json
import os
from datetime import datetime

# ======================================================
# 📂 JSON FILE-BASED STORAGE (no MongoDB)
# ======================================================

MEMORY_FILE = os.path.join(os.path.dirname(__file__), "memory.json")

EMPTY_MEMORY = {
    "tasks": [],
    "events": [],
    "important_words": []
}


def ensure_memory():
    """Create memory.json with default structure if it doesn't exist."""
    if not os.path.exists(MEMORY_FILE):
        save_memory(EMPTY_MEMORY)
        print("✅ memory.json created.")
    else:
        # Validate / patch existing file
        try:
            mem = _read_file()
            changed = False
            for key in EMPTY_MEMORY:
                if key not in mem:
                    mem[key] = EMPTY_MEMORY[key]
                    changed = True
            if changed:
                save_memory(mem)
        except Exception as e:
            print(f"⚠ Corrupted memory.json, resetting: {e}")
            save_memory(EMPTY_MEMORY)
    print("✅ Memory ready (JSON mode).")


# ─── internal helpers ──────────────────────────────────

def _read_file():
    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_file(data):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


# ─── public API ───────────────────────────────────────

def load_memory():
    """Return the full memory dict."""
    try:
        return _read_file()
    except Exception as e:
        print(f"⚠ Could not load memory: {e}")
        return dict(EMPTY_MEMORY)


def save_memory(memory):
    """Persist the full memory dict to disk."""
    try:
        _write_file(memory)
    except Exception as e:
        print(f"⚠ Could not save memory: {e}")


def add_item(data):
    """
    Add a task or event.
    data = {"text": "...", "type": "task"|"event", "source": "regex"|"llm"}
    """
    text   = (data.get("text")   or "").strip()
    type_  = (data.get("type")   or "").strip().lower()
    source = (data.get("source") or "regex").strip().lower()

    if not text:
        print("⚠ No text provided to add")
        return load_memory()

    item = {
        "text":       text,
        "type":       type_,
        "status":     "pending",
        "source":     source,
        "created_at": datetime.now().isoformat()
    }

    memory = load_memory()

    if type_ == "task":
        memory.setdefault("tasks", []).append(item)
        print(f"✅ Task added: {text} ({source})")
    elif type_ == "event":
        memory.setdefault("events", []).append(item)
        print(f"✅ Event added: {text} ({source})")
    else:
        print(f"⚠ Unknown type '{type_}' — not saved.")
        return memory

    save_memory(memory)
    return memory


def complete_item(data):
    """
    Mark an item as completed (removes it from the list).
    Accepts either:
      - a dict  {"text": "...", "type": "task"|"event"}
      - a plain str  (legacy keyword-match path)
    Returns a reply string.
    """
    memory = load_memory()

    # ── dict-style call (from llm_agent fuzzy match) ──
    if isinstance(data, dict):
        text  = (data.get("text") or "").strip()
        type_ = (data.get("type") or "").strip().lower()

        section = "tasks" if type_ == "task" else "events" if type_ == "event" else None

        if section and text:
            before = len(memory.get(section, []))
            memory[section] = [
                i for i in memory.get(section, [])
                if i.get("text", "").lower() != text.lower()
            ]
            if len(memory[section]) < before:
                save_memory(memory)
                return f"✅ Marked '{text}' as completed."

        # fallback: search both sections
        for sec in ("tasks", "events"):
            for item in memory.get(sec, []):
                if item.get("text", "").lower() == text.lower():
                    memory[sec].remove(item)
                    save_memory(memory)
                    return f"✅ Marked '{text}' as completed."

        return f"⚠ No matching item found for '{text}'."

    # ── legacy str-style call (keyword matching) ──
    message = str(data).lower().strip()
    message_words = set(message.split())

    best_key, best_item, best_score = None, None, 0

    for sec in ("tasks", "events"):
        for item in memory.get(sec, []):
            item_words = set(item.get("text", "").lower().split())
            common = message_words & item_words
            score = len(common) / max(len(item_words), 1)
            if score > best_score:
                best_score, best_key, best_item = score, sec, item

    if best_score >= 0.3 and best_item:
        memory[best_key].remove(best_item)
        save_memory(memory)
        text = best_item["text"]
        return f"✅ Marked '{text}' as completed (keyword match {round(best_score * 100)}%)."

    return "⚠ No matching task or event found to complete."


def get_all_items():
    """Return a flat list of all tasks + events."""
    memory = load_memory()
    return memory.get("tasks", []) + memory.get("events", [])
