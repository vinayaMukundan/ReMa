import os
import sys
import re
import requests
import heapq
from collections import defaultdict
from typing import List, Dict, Optional, Union

# Silence HF tokenizers warning after forks
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# --- Ollama config ---
OLLAMA_URL   = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_BIN   = os.getenv("OLLAMA_BIN", "/opt/homebrew/bin/ollama")  # your path
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral:instruct")
CALL_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "90"))  # seconds

# Labels that are too generic—fallback to keywords if we get these
GENERIC = {
    "general","misc","science/tech","world","health","disease",
    "psychiatry","neuroscience","diagnosis","treatment","research",
    "medicine","biology","technology","overview"
}

# -------------- small helpers --------------

STOP = {"and","of","the","to","for","in","with","on","as","was","are","is","an","by","at"}

def _clean_label(s: str) -> str:
    s = (s or "").strip().splitlines()[0]              # keep the first line only
    s = re.sub(r"^\s*[\[\(]?\d+[\]\)]?:\s*", "", s)    # drop leading "0:", "[1]:"
    s = s.replace("_", " ")                             # underscores -> spaces
    s = re.sub(r"[^\w\s\-&/]", " ", s)                 # strip punctuation
    s = re.sub(r"\d+", " ", s)                         # strip digits
    s = re.sub(r"\s+", " ", s).strip()
    toks = [t for t in s.split() if t]
    toks = [t for t in toks if t.lower() not in STOP] or s.split()
    titled = " ".join([w if w.isupper() else w.capitalize() for w in toks])[:60].strip()
    if not titled or len(titled.split()) < 2:
        return ""
    low = titled.lower()
    if low in GENERIC or low.replace(" ", "") in GENERIC:
        return ""
    return titled


def _topic_ids(topic_model):
    info = topic_model.get_topic_info()
    return [int(t) for t in info["Topic"].tolist() if t != -1]

def _topic_desc(topic_model, tid: int, top_k: int = 12,
                titles: Optional[Union[List[str], Dict[int, List[str]]]] = None,
                docs: Optional[List[str]] = None,
                include_examples: bool = True) -> str:
    """
    Build a description for a topic using *paper titles*.

    Args:
        topic_model: BERTopic model already fit on abstracts.
        tid: topic id.
        top_k: max titles to include in the description.
        titles:
            - EITHER a dict {tid: [titles...]}  (preferred)
            - OR a flat list of titles aligned 1:1 with `docs` (same order used to fit)
        docs: the exact abstracts list used to fit BERTopic (only needed when `titles` is a flat list).
        include_examples: whether to add a short 'examples' line.

    Returns:
        A string consumed by `_prompt_from_desc`, containing titles only.
    """

    # 1) Collect candidate titles for this topic
    cand: List[str] = []

    if isinstance(titles, dict):
        cand = list(titles.get(tid, []))
    elif isinstance(titles, list) and docs is not None:
        # Use assignments from abstracts to pick matching titles by index
        info = topic_model.get_document_info(docs)   # DataFrame with 'Topic' column
        # info.index corresponds to position in `docs` (and thus in `titles`)
        idxs = info.index[info["Topic"] == tid].tolist()
        cand = [titles[i] for i in idxs if 0 <= i < len(titles)]
    else:
        # Fallback: use representative docs; if they’re abstracts, we still pass them as titles
        try:
            cand = list(topic_model.get_representative_docs(tid) or [])
        except Exception:
            cand = []

    # 2) Clean: strip, drop empties, dedupe preserving order
    seen = set()
    cleaned: List[str] = []
    for t in cand:
        tt = " ".join(str(t).split())
        if tt and tt not in seen:
            seen.add(tt)
            cleaned.append(tt)

    # 3) Build description lines (titles only)
    titles_line = " | ".join(cleaned[:top_k])
    if include_examples:
        ex = " | ".join(cleaned[:3])
        return f"titles: {titles_line}\nexamples: {ex}"
    else:
        return f"titles: {titles_line}"



def _prompt_from_desc(desc: str) -> str:
    EXAMPLES = (
        "DESC: titles: Clozapine-Induced Neutropenia | Hematologic Monitoring in Schizophrenia | Managing Agranulocytosis in Clozapine Therapy\n"
        "NAME: Clozapine Safety And Hematologic Monitoring\n\n"
        "DESC: titles: BDNF and Memory Formation | Neurotrophic Signaling in the Hippocampus | Synaptic Plasticity Mechanisms\n"
        "NAME: BDNF And Synaptic Plasticity\n\n"
        "DESC: titles: MRI-Based Disease Prediction | Feature Selection for Clinical Models | Machine Learning Pipelines in Diagnosis\n"
        "NAME: Machine Learning In Neuropsychiatry\n\n"
    )
    return (
        "You name clusters/groups of research topics.\n"
        "Rules:\n"
        "- ONE short title for the cluster in (3–6 words)\n"
        "- Use SPACES only. No underscores. No numbers. No punctuation.\n"
        "- Be specific; avoid generic words (World, Health, Disease, Science/Tech).\n"
        "- Avoid function words unless needed (and, of, with, was, to).\n\n"
        f"{EXAMPLES}"
        f"DESC: {desc}\n"
        "NAME:"
    )


def _ollama_healthcheck():
    print(f"[LLM] Using Ollama HTTP at: {OLLAMA_URL}")
    print(f"[LLM] Ollama binary (for reference): {OLLAMA_BIN}")
    try:
        v = requests.get(f"{OLLAMA_URL}/api/version", timeout=5).json()
        print(f"[LLM] Server version: {v.get('version', 'unknown')}")
    except Exception as e:
        print(f"[LLM][ERROR] Cannot reach Ollama server at {OLLAMA_URL}. "
              f"Start it with `ollama serve` or `brew services start ollama`.\n{e}")
        raise
    try:
        tags = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5).json()
        names = [m.get("name","") for m in tags.get("models",[])]
        print(f"[LLM] Models available: {', '.join(names) or '(none)'}")
        if OLLAMA_MODEL not in names:
            print(f"[LLM][WARN] Model '{OLLAMA_MODEL}' not found. "
                  f"Run: `{OLLAMA_BIN} pull {OLLAMA_MODEL}`")
    except Exception as e:
        print(f"[LLM][WARN] Could not list models: {e}")

def _ollama_generate(prompt: str, timeout=CALL_TIMEOUT) -> str:
    r = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "keep_alive": "30m"},
        timeout=timeout,
    )
    r.raise_for_status()
    data = r.json()
    return (data.get("response") or "").strip()

def topk_titles_by_topic_prob(topic_model, titles, top_k=12):
    topics = getattr(topic_model, "topics_", None)
    probs  = getattr(topic_model, "probabilities_", None)
    if topics is None or probs is None:
        raise ValueError("Need topic_model.topics_ and topic_model.probabilities_. "
                         "Ensure calculate_probabilities=True during fit.")

    n = len(titles)
    if len(topics) != n or probs.shape[0] != n:
        raise ValueError("Mismatch: titles, topics_, probabilities_ length.")

    # min-heaps per topic: store (strength, title); keep only top_k
    heaps = defaultdict(list)

    for i, (title, tid) in enumerate(zip(titles, topics)):
        if tid == -1:
            continue  # skip outliers
        s = float(probs[i, tid])  # membership strength for its assigned topic
        h = heaps[tid]
        if len(h) < top_k:
            heapq.heappush(h, (s, title))
        else:
            # keep the largest top_k by popping the smallest
            heapq.heappushpop(h, (s, title))

    # finalize: sort descending by strength
    titles_by_tid = {
        tid: [t for s, t in sorted(h, key=lambda x: x[0], reverse=True)]
        for tid, h in heaps.items()
    }
    return titles_by_tid

# Auto kill feature
import subprocess, time, signal
from contextlib import contextmanager

def _ollama_is_up() -> bool:
    try:
        requests.get(f"{OLLAMA_URL}/api/version", timeout=2)
        return True
    except Exception:
        return False

def _start_ollama_server() -> subprocess.Popen:
    # Start 'ollama serve' detached (quiet stdout/stderr if you like)
    print(f"[LLM] Starting Ollama server: {OLLAMA_BIN} serve")
    p = subprocess.Popen(
        [OLLAMA_BIN, "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid if hasattr(os, "setsid") else None,  # mac/linux: own process group
    )
    # Wait for it to come up
    for _ in range(50):
        if _ollama_is_up():
            print("[LLM] Ollama is up.")
            return p
        time.sleep(0.1)
    # If we get here, startup failed
    try:
        p.terminate()
    except Exception:
        pass
    raise RuntimeError("Ollama failed to start in time.")

def _stop_ollama_server(proc: subprocess.Popen):
    # Try graceful SIGINT/SIGTERM
    try:
        if hasattr(os, "getpgid") and hasattr(os, "killpg"):
            os.killpg(os.getpgid(proc.pid), signal.SIGINT)
        else:
            proc.terminate()
    except Exception:
        pass
    # Give it a moment, then force kill if needed
    try:
        proc.wait(timeout=5)
    except Exception:
        try:
            if hasattr(os, "getpgid") and hasattr(os, "killpg"):
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            else:
                proc.kill()
        except Exception:
            pass
    print("[LLM] Ollama server stopped.")

@contextmanager
def manage_ollama_server():
    """Start Ollama if not running; stop it on exit if we started it."""
    started_proc = None
    already_running = _ollama_is_up()
    try:
        if not already_running:
            started_proc = _start_ollama_server()
        yield
    finally:
        # Always try to unload the model from memory
        try:
            _ollama_stop_model(OLLAMA_MODEL)
        except Exception:
            pass
        # Only stop the server if we started it
        if started_proc is not None:
            _stop_ollama_server(started_proc)

# -------------- main API --------------

def perform_labelling(topic_model, titles):
    with manage_ollama_server():
        """
        Rename all BERTopic topics using Ollama (Mistral) via HTTP API.
        Performs logging, health checks, timeouts, retry, and normalization.
        """
        _ollama_healthcheck()

        topic_ids = _topic_ids(topic_model)
        n = len(topic_ids)
        print(f"[LLM] Topics to label: {n}")

        titles_by_tid = topk_titles_by_topic_prob(topic_model, titles, top_k=12)

        # Build descriptors and show a preview of the first prompt
        descs = [_topic_desc(topic_model, tid, top_k=12, titles=titles_by_tid)
                 for tid in topic_ids if tid in titles_by_tid]
        prompts = [_prompt_from_desc(d) for d in descs]
        if n:
            preview = prompts[0].replace("\n", " ")[:240]
            print(f"[LLM] First prompt preview: {preview}…")

        labels = {}
        print("[LLM] Starting generation…")
        for i, (tid, prompt) in enumerate(zip(topic_ids, prompts), start=1):
            sys.stdout.write(f"\r  → {i}/{len(topic_ids)} ");
            sys.stdout.flush()

            # first try
            try:
                out = _ollama_generate(prompt, timeout=CALL_TIMEOUT)
            except Exception:
                out = ""

            try:
                name = _clean_label(out)
            except Exception:
                name = out

                # retry (stricter) if low quality
            if not name:
                strict_desc = descs[i - 1] + "\nFocus on the scientific subject; avoid function words."
                strict_prompt = _prompt_from_desc(strict_desc)
                try:
                    out2 = _ollama_generate(strict_prompt, timeout=CALL_TIMEOUT)
                except Exception:
                    out2 = ""
                name = _clean_label(out2)

            # final fallback
            if not name:
                kws = [w for (w, _s) in (topic_model.get_topic(tid) or [])[:4]]
                name = " ".join(w.capitalize() for w in kws) if kws else f"Topic {tid}"

            labels[tid] = name
            # dt = time.time() - t0
            # sys.stdout.write(f"[{dt:.1f}s] {name[:40]}\033[K");
            # sys.stdout.flush()
        print()
        # apply to model for viz
        try:
            topic_model.set_topic_labels(labels)
        except Exception:
            pass

        # set_topic_labels + finish logs
        return topic_model, labels