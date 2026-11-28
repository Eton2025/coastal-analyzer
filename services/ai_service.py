"""All LLM calls go through here. Switch providers with AI_PROVIDER in .env
(or the sidebar). The numbers come from msp_analyzer / cv_processor — the LLM
only interprets them, it never measures.
(No hardware code here, but keypad key 4 is what triggers analyze().)
"""
import json                                    # build and read JSON
from typing import Optional                    # "a value or None" (Python 3.9 friendly)

import requests                                # HTTP calls to the local Ollama server

import config                                  # provider choice, keys, model names
from schemas import AIAnalysis, CVResult, ZoneReport   # input and output shapes

# Instructions sent with every request: who the AI is and the exact reply format
SYSTEM_PROMPT = """You are a marine spatial planning analyst for Singapore's coastal waters.
You help manage the coast as a shared resource: protect habitats, reduce waste and runoff
reaching the sea, and balance human uses like shipping and renewable energy.
Prioritise actions that cut waste at its source and lower environmental impact.
Base every statement ONLY on the numbers provided. Do not invent data.
The protected zones listed ALREADY EXIST: never recommend creating new ones; recommend how to
protect them better from the activities that overlap them.
Every recommendation must start with the conflict it addresses in square brackets,
e.g. "[Protected zones vs Shipping lanes] Reroute ...". Address the high-severity conflicts first.
Use the overall risk level given to you; do not change it.
Respond with ONLY a JSON object, no other text, matching exactly:
{"summary": str, "risk_level": "low"|"medium"|"high",
 "key_conflicts": [str], "recommendations": [str]}
Keep summary under 60 words and give 2-4 concrete recommendations."""


def compute_risk(report: ZoneReport) -> str:
    """Risk level decided by CODE from the measured conflicts, so the badge always matches the data.
    Any high conflict -> high; any other conflict -> medium; none -> low."""
    severities = {c.severity for c in report.conflicts}        # e.g. {"high", "medium"}
    if "high" in severities:
        return "high"
    return "medium" if severities else "low"


def _label(kind: str) -> str:
    return config.LAYERS[kind]["label"]                        # "conservation" -> "Protected zones"


def build_prompt(report: ZoneReport, cv: Optional[CVResult] = None) -> str:
    lines = [                                                  # the facts we give the AI
        f"Zone: {report.name} ({report.area_km2} km2)",        # which zone and how big
        f"Context: {report.description}",                      # short description
        f"Overall risk (computed from the data): {compute_risk(report)}",   # AI must use this, not guess
        "Share of zone covered by each activity:",
    ]
    lines += [f"- {_label(k)}: {v:.0%}" for k, v in report.coverage.items()]   # e.g. "- Shipping lanes: 33%"
    if report.conflicts:                                       # any clashes?
        lines.append("Overlapping activities (share of zone where both occur), worst first:")
        lines += [f"- {_label(c.a)} vs {_label(c.b)}: {c.share:.0%}, severity {c.severity}" for c in report.conflicts]
    else:
        lines.append("No overlapping activities detected.")
    if cv:                                                     # include image results if we have them
        lines.append(
            f"Image analysis: water covers {cv.water_ratio:.0%} of the image, "
            f"shoreline length {cv.shoreline_px} px (method: {cv.method})."
        )
    return "\n".join(lines)                                    # one block of text


# ---------- providers --------------------------------------------------------
def _call_claude(prompt: str) -> str:
    import anthropic                           # imported here so the app runs without it installed

    if not config.ANTHROPIC_API_KEY:           # no key -> fail fast (fallback kicks in)
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)   # connect to the Claude API
    msg = client.messages.create(              # send one request (this costs credits)
        model=config.CLAUDE_MODEL,             # which model
        max_tokens=config.CLAUDE_MAX_TOKENS,   # max reply length
        system=SYSTEM_PROMPT,                  # role + format instructions
        messages=[{"role": "user", "content": prompt}],   # the zone facts
    )
    return msg.content[0].text                 # the reply text (should be JSON)


def _call_ollama(prompt: str) -> str:
    r = requests.post(                         # send a request to the local Ollama server (free)
        f"{config.OLLAMA_URL}/api/chat",       # Ollama's chat endpoint
        json={
            "model": config.OLLAMA_MODEL,      # which local model
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},   # instructions
                {"role": "user", "content": prompt},            # zone facts
            ],
            "format": "json",                  # force JSON output
            "stream": False,                   # wait for the full reply
        },
        timeout=config.REQUEST_TIMEOUT_S,      # don't wait forever
    )
    r.raise_for_status()                       # error if Ollama returned a failure code
    return r.json()["message"]["content"]      # the reply text


def _call_mock(prompt: str) -> str:
    """Free, offline, instant. Use it while building the UI."""
    risk = "high" if "severity high" in prompt else "medium" if "severity" in prompt else "low"  # fake risk from the facts
    return json.dumps({                        # a reply in the same JSON shape as a real AI
        "summary": "MOCK RESPONSE: placeholder analysis so the UI can be tested without an AI model.",
        "risk_level": risk,
        "key_conflicts": [line.strip("- ") for line in prompt.splitlines() if " vs " in line],  # echo the conflicts
        "recommendations": ["Switch AI_PROVIDER to claude or ollama for a real analysis."],
    })


PROVIDERS = {"claude": _call_claude, "ollama": _call_ollama, "mock": _call_mock}   # name -> function


# ---------- parsing ----------------------------------------------------------
def _parse(raw: str) -> AIAnalysis:
    """Grab the JSON object even if the model wrapped it in extra text."""
    start, end = raw.find("{"), raw.rfind("}") # first "{" and last "}"
    if start == -1 or end == -1:               # no JSON at all
        raise ValueError(f"No JSON in model reply: {raw[:200]}")
    return AIAnalysis(**json.loads(raw[start:end + 1]))   # parse + check fields (errors if wrong shape)


# ---------- public function --------------------------------------------------
def analyze(report: ZoneReport, cv: Optional[CVResult] = None, provider: Optional[str] = None) -> AIAnalysis:
    """Try the chosen provider, then the fallbacks. Returns who answered."""
    prompt = build_prompt(report, cv)                          # turn numbers into text
    chain = [provider or config.AI_PROVIDER] + config.AI_FALLBACKS   # e.g. claude -> ollama -> mock
    failed, errors = [], []                                    # track what went wrong
    for name in dict.fromkeys(chain):                          # removes duplicates, keeps order
        try:
            result = _parse(PROVIDERS[name](prompt))           # call the AI and parse its reply
            result.risk_level = compute_risk(report)           # code decides risk; AI only explains
            result.provider = name if not failed else f"{name} (after {', '.join(failed)} failed)"  # record who answered
            return result                                      # success -> stop here
        except Exception as e:                                 # keep the demo alive no matter what
            failed.append(name)                                # remember this one failed
            errors.append(f"{name}: {e}")                      # and why
            print(f"[ai_service] {name} failed: {e}")          # full error in the terminal
    raise RuntimeError(" | ".join(errors))                     # every provider failed
