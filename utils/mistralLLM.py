# utils/mistralLLM.py
import os
import sys
import time
import re
import requests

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
    s = (s or "").strip().splitlines()[0]              # keep first line only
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

def _topic_desc(topic_model, tid, top_k=12, titles=None):
    kws = [w for (w, _s) in (topic_model.get_topic(tid) or [])[:top_k]]
    try:
        reps = topic_model.get_representative_docs(tid)[:3]  # optional, may be empty
    except Exception:
        reps = []
    ex  = " | ".join(reps)
    return f"keywords: {', '.join(kws)}\nexamples: {ex}"


def _prompt_from_desc(desc: str) -> str:
    EXAMPLES = (
        "DESC: keywords: clozapine, neutropenia, agranulocytosis, monitoring\n"
        "      examples: Clozapine-Induced Neutropenia | Hematologic Monitoring in Schizophrenia\n"
        "TITLE: Clozapine Safety And Hematologic Monitoring\n\n"
        "DESC: keywords: bdnf, neurotrophic, synaptic plasticity, hippocampus\n"
        "      examples: BDNF And Cognitive Function | Neurotrophic Signaling In The Brain\n"
        "TITLE: BDNF And Synaptic Plasticity\n\n"
        "DESC: keywords: machine learning, feature selection, prediction, classification\n"
        "      examples: Predictive Modeling Using MRI Data | Machine Learning Approaches To Diagnosis\n"
        "TITLE: Machine Learning In Neuropsychiatry\n\n"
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
        "TITLE:"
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

# -------------- main API --------------

def perform_labelling(topic_model, abstracts):
    """
    Rename all BERTopic topics using Ollama (Mistral) via HTTP API.
    Adds logging, health checks, timeouts, retry, and normalization.
    """
    start = time.time()
    _ollama_healthcheck()

    topic_ids = _topic_ids(topic_model)
    n = len(topic_ids)
    print(f"[LLM] Topics to label: {n}")

    # Build descriptors and show a preview of the first prompt
    descs   = [_topic_desc(topic_model, tid, top_k=12) for tid in topic_ids]
    prompts = [_prompt_from_desc(d) for d in descs]
    if n:
        preview = prompts[0].replace("\n", " ")[:240]
        print(f"[LLM] First prompt preview: {preview}…")

    labels = {}
    print("[LLM] Starting generation…")
    for i, (tid, prompt) in enumerate(zip(topic_ids, prompts), start=1):
        t0 = time.time()
        sys.stdout.write(f"\r  → {i}/{len(topic_ids)} ");
        sys.stdout.flush()

        # >>> PLACE THE SNIPPET HERE (replaces your old generation/cleaning) <<<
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

    # ... (set_topic_labels + finish logs)
    return topic_model, labels