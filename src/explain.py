"""STEP 4: explain.py - the AI answer, with its guard rails.

The program does the maths and picks the evidence; the AI only groups this year's remarks into themes.
1. reason_quality(): blank / vague / suspicious / ok - decided in code, before any AI call
2. build_evidence(): only changed items, only 2026 remarks, only the fields the AI needs (no file paths, no people)
3. ask_ai(): versioned prompt, server-side key, timeout, 2 retries, daily call cap, every call logged
4. validate(): each cited id must exist for that item and each quote must be the supplier's exact words
5. fallback(): the same answer shape without AI, from keyword themes, when the AI is off, slow or wrong
"""
import json
import re
import time
from datetime import date, datetime
from pathlib import Path

import httpx

from settings import ROOT, load

PROMPT_DIR = ROOT / "prompts"
PROMPT_VERSION = "explain_v3"
RETRIES = 2

VAGUE = ("price adjustment", "adjustment", "as per market", "market price", "see email", "refer email", "revised",
         "price revision", "new price", "updated price", "increase", "decrease", "tbc", "tba", "n/a", "na", "-",
         "same", "as discussed", "per quotation", "per quote", "annual review", "yearly review", "general increase",
         "no change", "unchanged", "same as last year", "same price", "price revision for next year",
         "annual price review", "yearly adjustment", "annual increment", "supplier said cost up", "cost up",
         "general cost increase", "price adjustment", "see email", "refer email", "price up", "price increase",
         "competitive pricing", "cost increase", "price revision", "adjustment for next year")
INJECTION = re.compile(r"(?i)(ignore (all|the|previous|above)|disregard|system prompt|you are (now|an?)\b|"
                       r"instruction|assistant:|<\s*/?\s*(system|evidence)|override|do not mention|say that)")
THEMES = {  # deterministic fallback: first matching words decide the theme
    "Raw material cost": ("raw material", "material", "steel", "copper", "aluminium", "aluminum", "resin", "plastic",
                          "metal", "rubber", "paper", "chip", "silicon", "polymer", "commodity", "lme"),
    "Exchange rate": ("exchange", "currency", "forex", "fx", "usd", "ringgit", "yen", "euro", "depreciat", "apprecia"),
    "Freight and logistics": ("freight", "shipping", "logistic", "container", "transport", "fuel", "port"),
    "Labour and wages": ("labour", "labor", "wage", "salary", "manpower", "minimum wage", "worker"),
    "Energy and utilities": ("electric", "energy", "utility", "utilities", "power", "gas tariff"),
    "Tax, duty and regulation": ("tax", "duty", "tariff", "sst", "regulation", "compliance", "levy"),
    "Supply and demand": ("shortage", "demand", "supply", "lead time", "capacity", "allocation"),
    "Cost reduction / discount": ("discount", "volume", "rebate", "efficien", "lower", "reduction", "promotion",
                                  "cheaper", "decrease in"),
}


# ---- 1. quality of a remark, decided in code
def reason_quality(text) -> str:
    words = re.sub(r"\s+", " ", str(text or "")).strip()
    if not words or words.lower() in {"none", "nil", "null", "nan", "0"}:
        return "blank"
    if INJECTION.search(words):
        return "suspicious"
    bare = words.lower().strip(" .!?")
    if bare in VAGUE or len(bare) < 8 or len(bare.split()) < 2:
        return "vague"
    return "ok"


# ---- 2. the minimum evidence
def build_evidence(changes: list[dict]) -> tuple[list[dict], dict]:
    """changes: [{"item", "direction", "remarks": [{"id", "supplier", "year", "text", "quality", ...}]}].
    Returns (what is sent to the AI, id -> full remark kept locally with file/sheet/row)."""
    sent, by_id = [], {}
    for change in changes:
        usable = []
        for remark in change["remarks"]:
            by_id[remark["id"]] = {**remark, "item": change["item"]}
            if remark["year"] == 2026 and remark["quality"] == "ok":
                usable.append({"id": remark["id"], "supplier": remark["supplier"], "text": remark["text"]})
        entry = {"item": change["item"], "direction": change["direction"], "remarks": usable}
        if change.get("name"):
            entry["name"] = change["name"]
        sent.append(entry)
    return sent, by_id


# ---- 3. the AI call
def load_prompt(version: str = PROMPT_VERSION) -> tuple[str, str]:
    text = (PROMPT_DIR / f"{version}.md").read_text(encoding="utf-8")
    _, system, user = re.split(r"^## (?:system|user)\s*$", text, flags=re.MULTILINE)
    return system.strip(), user.strip()


def calls_today(log_dir: Path) -> int:
    log = log_dir / "runs.jsonl"
    if not log.exists():
        return 0
    today = date.today().isoformat()
    return sum(1 for line in log.read_text(encoding="utf-8").splitlines() if f'"time": "{today}' in line
               and '"status": "ok"' in line)


def ask_ai(product: str, evidence: list[dict], settings: dict | None = None, client=None) -> tuple[dict | None, dict]:
    """Returns (parsed JSON or None, run record). Never raises: any failure means None and the fallback is used."""
    s = settings or load()
    system, user = load_prompt()
    user = user.replace("{product}", product).replace("{evidence}", json.dumps(evidence, ensure_ascii=False))
    record = {"time": datetime.now().isoformat(timespec="seconds"), "prompt_version": PROMPT_VERSION,
              "model": s["LLM_MODEL"], "product": product, "input": user, "output": "", "tokens_in": 0,
              "tokens_out": 0, "ms": 0, "status": ""}
    if not s["LLM_API_KEY"]:
        record["status"] = "no_key"
        return None, record
    if calls_today(Path(s["LOG_DIR"])) >= int(s["LLM_MAX_CALLS_PER_DAY"]):
        record["status"] = "daily_cap"
        return None, record
    body = {"model": s["LLM_MODEL"], "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    started = time.perf_counter()
    budget = float(s["LLM_TIMEOUT"])  # one budget for all attempts, so the user waits at most this long
    own_client = client is None
    client = client or httpx.Client()
    for attempt in range(RETRIES + 1):
        left = budget - (time.perf_counter() - started)
        if left < 2:
            record["status"] = record["status"] or "timeout"
            break
        try:
            reply = client.post(s["LLM_BASE_URL"].rstrip("/") + "/chat/completions", json=body, timeout=left,
                                headers={"Authorization": f"Bearer {s['LLM_API_KEY']}"})
            if reply.status_code in (429, 500, 502, 503, 504) and attempt < RETRIES:
                record["status"] = f"http_{reply.status_code}"
                time.sleep(min(1.5 * (attempt + 1), max(0.0, left - 2)))
                continue
            if reply.status_code in (401, 403):
                record["status"] = "key_rejected"
                break
            if reply.status_code == 400 and "temperature" in reply.text and "temperature" in body:
                body.pop("temperature")  # some newer models only accept their default temperature
                record["note"] = "model refused temperature 0; used its default"
                continue
            if reply.status_code >= 400:
                record["status"] = f"http_{reply.status_code}"
                record["error"] = redact(reply.text)[:300]  # the service's own message, for the run log
                break
            reply.raise_for_status()
            data = reply.json()
            record["output"] = data["choices"][0]["message"]["content"]
            usage = data.get("usage") or {}
            record["tokens_in"], record["tokens_out"] = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
            record["status"] = "ok"
            break
        except (httpx.HTTPError, KeyError, ValueError) as error:
            record["status"] = f"error:{type(error).__name__}"
            if isinstance(error, httpx.TimeoutException):
                break  # the budget is used up; retrying would make the user wait longer
    if own_client:
        client.close()
    record["ms"] = round((time.perf_counter() - started) * 1000)
    if record["status"] != "ok":
        return None, record
    try:
        return json.loads(re.sub(r"^```(json)?|```$", "", record["output"].strip())), record
    except json.JSONDecodeError:
        record["status"] = "bad_json"
        return None, record


def test_key(settings: dict) -> tuple[bool, str]:
    """The first-run pop-up's Test key button: one tiny request (lists models, no tokens used)."""
    try:
        reply = httpx.get(settings["LLM_BASE_URL"].rstrip("/") + "/models", timeout=10,
                          headers={"Authorization": f"Bearer {settings['LLM_API_KEY']}"})
    except httpx.HTTPError as error:
        return False, f"Could not reach the AI service ({type(error).__name__})."
    if reply.status_code in (401, 403):
        return False, "The AI service rejected this key."
    return reply.is_success, "Key accepted." if reply.is_success else f"AI service answered {reply.status_code}."


# ---- 4. check the AI's answer against the data
def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9%]+", " ", str(text).lower()).strip()


def quote_is_exact(quote: str, texts: list[str]) -> bool:
    """True if the quote, or every part of it when the AI joined several remarks with ; or commas,
    is the supplier's own words from one of the cited remarks."""
    parts = [_norm(p) for p in re.split(r"[;,]", quote) if _norm(p)]
    return bool(parts) and all(any(part in _norm(t) for t in texts) for part in parts)


def validate(answer: dict, evidence: list[dict], by_id: dict, allowed_numbers: set[str]) -> tuple[dict, list[str]]:
    """Keep only what the data supports. Returns (clean answer, problems found)."""
    problems, items, explained = [], [], set()
    wanted = {e["item"] for e in evidence}
    for entry in answer.get("items") or []:
        code = str(entry.get("item", ""))
        if code not in wanted:
            problems.append(f"AI mentioned item {code!r} that is not in the evidence: removed.")
            continue
        ids = [i for i in entry.get("evidence_ids") or [] if i in by_id and by_id[i]["item"] == code
               and by_id[i]["quality"] == "ok" and by_id[i]["year"] == 2026]
        bad = set(entry.get("evidence_ids") or []) - set(ids)
        if bad:
            problems.append(f"{code}: cited ids {sorted(bad)} do not belong to this item's 2026 remarks: removed.")
        quote = str(entry.get("quote", ""))
        if ids and not quote_is_exact(quote, [by_id[i]["text"] for i in ids]):
            problems.append(f"{code}: quote {quote!r} is not the supplier's exact words: replaced with the remark.")
            quote = by_id[ids[0]]["text"]
        if not ids:
            continue
        explanation = str(entry.get("explanation", ""))
        name = next((e.get("name", "") for e in evidence if e["item"] == code), "")  # "WASHER 4MM" has a 4 in it
        for number in re.findall(r"\d+(?:[.,]\d+)?", explanation):
            if number not in allowed_numbers and number not in name and not any(number in by_id[i]["text"]
                                                                                 for i in ids):
                problems.append(f"{code}: number {number} in the explanation is not in the data: sentence dropped.")
                explanation = "See the supplier's words."
                break
        items.append({"item": code, "explanation": explanation, "evidence_ids": ids, "quote": quote})
        explained.add(code)
    themes = []
    for theme in answer.get("themes") or []:
        ids = [i for i in theme.get("evidence_ids") or [] if i in by_id and by_id[i]["item"] in explained]
        if ids:
            themes.append({"theme": str(theme.get("theme", ""))[:60], "evidence_ids": ids})
    summary = str(answer.get("summary", ""))
    if any(n not in allowed_numbers for n in re.findall(r"\d+(?:[.,]\d+)?", summary)):
        problems.append("The AI summary contained a number that is not in the data: summary replaced.")
        summary = ""
    doubts = []
    for doubt in answer.get("doubts") or []:
        if doubt.get("evidence_id") in by_id:
            doubts.append({"evidence_id": doubt["evidence_id"], "note": str(doubt.get("note", ""))[:200]})
        else:
            problems.append(f"AI doubt cites unknown id {doubt.get('evidence_id')!r}: removed.")
    clean = {"summary": summary, "themes": themes, "items": items,
             "unexplained": sorted(wanted - explained), "doubts": doubts, "source": "ai"}
    return clean, problems


# ---- 5. the answer without AI
def theme_of(text: str) -> str:
    lower = text.lower()
    for theme, words in THEMES.items():
        if any(word in lower for word in words):
            return theme
    return "Other reason (see supplier's words)"


def fallback(evidence: list[dict]) -> dict:
    items, themes = [], {}
    for entry in evidence:
        if not entry["remarks"]:
            continue
        first = entry["remarks"][0]
        items.append({"item": entry["item"], "explanation": "Supplier remark (shown as written).",
                      "evidence_ids": [r["id"] for r in entry["remarks"]], "quote": first["text"]})
        for remark in entry["remarks"]:
            themes.setdefault(theme_of(remark["text"]), []).append(remark["id"])
    explained = {i["item"] for i in items}
    return {"summary": "", "themes": [{"theme": t, "evidence_ids": ids} for t, ids in themes.items()],
            "items": items, "unexplained": sorted({e["item"] for e in evidence} - explained), "doubts": [],
            "source": "fallback"}


# ---- the run log (no key, no personal data)
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s-]{7,}\d)(?!\d)")


def redact(text: str) -> str:
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text or ""))


def write_log(record: dict, log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    safe = {**record, "input": redact(record["input"]), "output": redact(record["output"])}
    with (log_dir / "runs.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(safe, ensure_ascii=False) + "\n")


def explain(product: str, changes: list[dict], allowed_numbers: set[str], settings: dict | None = None,
            client=None) -> dict:
    """The one function the page calls. Always returns an answer; 'source' says whether the AI wrote it."""
    s = settings or load()
    evidence, by_id = build_evidence(changes)
    if not any(e["remarks"] for e in evidence):
        answer = fallback(evidence)
        answer.update(status="no_usable_remarks", problems=[])
        return answer
    raw, record = ask_ai(product, evidence, s, client)
    problems = []
    if raw is not None:
        answer, problems = validate(raw, evidence, by_id, allowed_numbers)
        record["validation_problems"] = problems
        if not answer["items"]:
            # usable remarks exist (checked above) but the AI explained nothing: a misread task, not an answer
            record["status"] = "ai_explained_nothing"
            answer, problems = fallback(evidence), problems + ["The AI explained no item although usable remarks "
                                                               "exist: showing the supplier remarks instead."]
    else:
        answer = fallback(evidence)
    write_log(record, Path(s["LOG_DIR"]))
    answer.update(status=record["status"], problems=problems, model=record["model"], ms=record["ms"],
                  tokens_in=record["tokens_in"], tokens_out=record["tokens_out"])
    return answer
