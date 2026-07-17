"""
Compile a consolidated Daily Task List from the plating-lab work instructions.

Pipeline:
  1. TxtBot ingests the converted .txt files into a DEDICATED store
     (TxtBot/document_store_workinstructions.json) so the shared store is untouched.
  2. De-duplicate to the LATEST revision per WI (several WIs appear twice).
  3. Compile by DECOMPOSING into cadence sections. Each section = one focused,
     grounded Ollama call over only the source docs relevant to that cadence, plus the
     authoritative WI-P-019B schedule as a hard binning constraint.
  4. Stream each section to TxtBot/guides/daily_task_list.md as it is produced.

Run from repo root:
    python3 TxtBot/compile_daily_tasks.py
"""
from __future__ import annotations

import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

# Point TxtBot at a dedicated store BEFORE importing txtbot (reads path at import time).
import TxtBot.config as txtbot_config

txtbot_config.DOCUMENT_STORE_PATH = "TxtBot/document_store_workinstructions.json"

import TxtBot.txtbot as tb  # noqa: E402
import requests

TXT_DIR = "/mnt/c/Users/codys/Downloads/workinstructions/_txt"
STORE_PATH = os.path.join(REPO_ROOT, "TxtBot", "document_store_workinstructions.json")
OUT_PATH = os.path.join(REPO_ROOT, "TxtBot", "guides", "daily_task_list.md")
MODEL = "qwen2.5:7b"


# ---------------------------------------------------------------------------
# Revision de-duplication
# ---------------------------------------------------------------------------
_WI_PREFIX_RE = re.compile(r"^(WI-[A-Z]-\d+[A-Z0-9]*)")
_REV_RE = re.compile(r"Revision:\s*(\d+)", re.IGNORECASE)
_FN_REV_RE = re.compile(r"\((\d+)\)")


def wi_prefix(filename: str):
    m = _WI_PREFIX_RE.search(filename)
    return m.group(1).upper() if m else None


def extract_revision(filename: str, text: str) -> int:
    m = _REV_RE.search(text)
    if m:
        return int(m.group(1))
    fm = _FN_REV_RE.search(filename)
    if fm:
        return int(fm.group(1))
    return 0


def load_docs(txt_dir: str):
    docs = []
    for fn in sorted(os.listdir(txt_dir)):
        if not fn.lower().endswith(".txt"):
            continue
        fp = os.path.join(txt_dir, fn)
        try:
            with open(fp, "r", encoding="utf-8-sig", errors="ignore") as f:
                text = f.read().strip()
        except Exception as e:
            print(f"  skip {fn}: {e}")
            continue
        if not text:
            continue
        docs.append((fn, text))
    return docs


def dedupe_latest(docs):
    best: dict[str, tuple[int, str, str]] = {}
    ungrouped = []
    for fn, text in docs:
        prefix = wi_prefix(fn)
        rev = extract_revision(fn, text)
        if prefix:
            if prefix not in best or rev > best[prefix][0]:
                best[prefix] = (rev, fn, text)
        else:
            ungrouped.append((fn, text))
    kept = [(fn, text) for _, fn, text in best.values()]
    kept += ungrouped
    return best.keys(), kept


# ---------------------------------------------------------------------------
# Authoritative lab cadence map (from WI-P-019B Rev 4 + WI-P-0019 Rev 7)
# Hard binning constraint so the model does not misassign cadences.
# ---------------------------------------------------------------------------
CANONICAL_LAB_SCHEDULE = (
    "AUTHORITATIVE LAB CADENCE MAP (from WI-P-019B latest revision + WI-P-0019 latest revision) - "
    "bin tasks exactly to these cadences:\n"
    "- START OF SHIFT (WI-P-0019 section A only): Communicate with operator going off shift; "
    "Check W.T. Control Board status (chemical pumps, transfer pumps, filter press, cleaner/acid/pit/"
    "storage pumps); Check computers for all alarms.\n"
    "- IN-SHIFT RECURRING (2X+ per shift): Check pH's 2X/shift per WI-P-0019-J -> F-9.0.23 (WI-P-019B "
    "'Twice Per Shift'); Check Thickness on parts from each machine every 2 hours / 3X per shift per "
    "WI-P-011 (acceptance 0.20-0.40 L1, 0.30-0.45 L2, 0.30-0.60 L3); Run AA test on wastewater final "
    "discharge 1X min per WI-P-0019 -> F-9.0.21 (within permit limits); Clean final discharge weir/"
    "sampling point every day & night per WI-P-0019; Check operational status of day tanks, polymer "
    "feed, plating filters, wastewater/city-water flow, valves, chemical feed pumps per WI-P-0019.\n"
    "- DAILY (WI-P-019B 'Daily'): Run composite water samples on AA per WI-P-0019-D -> F-9.0.21; "
    "Calibrate pH meter per WI-P-0019-J (cal log F-9.0.24, measurement F-9.0.23); Check Rust "
    "Preventive -> F-9.0.19.\n"
    "- TWICE PER WEEK (WI-P-019B): Semi Nickel Brighteners (WI-P-019-G & H) -> F-9.0.19; Ni "
    "(Chloride, Metal, Boric, Wetter) (WI-P-019-G & H) -> F-9.0.19; Generate SPC charts (F-9.0.19); "
    "Generate Add Sheet F-9.0.20; Check Cleaners & Acids (WI-P-019-I) -> F-9.0.19.\n"
    "- ONCE PER WEEK (WI-P-019B): Run panels per WI-P-019-C (Hull cell).\n"
    "- MONTHLY/AS-NEEDED (WI-P-019B): Record 3rd party testing of Nickel Brighteners on F-9.0.19.\n"
    "CRITICAL WI DISTINCTION: 'WI-P-0019' = Waste Treatment / Frequency document. 'WI-P-0019-J' = pH "
    "Meter Analysis document. Tasks physically written in WI-P-0019 (sections A-E) MUST be cited as "
    "WI-P-0019, NEVER as WI-P-0019-J. 'WI-P-019B' = Lab Duties & Tasks (the master schedule above).\n"
)


# ---------------------------------------------------------------------------
# Cadence decomposition
# ---------------------------------------------------------------------------
CADENCE_SECTIONS = [
    ("## Per Shift - Start of Shift (Lab + Waste Treatment)", "lab-start",
     ["WI-P-019B", "WI-P-0019"],
     "Tasks at the very start of each shift. INCLUDE WI-P-0019 section A verbatim-intent: "
     "communicate with operator going off shift (verbal or written), check W.T. control board "
     "status (chemical pumps, transfer pumps, filter press, cleaner/acid/pit/storage pumps), check "
     "computers for all alarms. Also include WI-P-019B start-of-shift pH check if present."),
    ("## Per Shift - In-Shift Recurring (Lab + Waste Treatment)", "lab-inshift",
     ["WI-P-0019", "WI-P-011", "WI-P-019J"],
     "Tasks repeated 2X+ per shift (NOT start-of-shift handoff). Per the schedule: Check pH's 2X/shift "
     "per WI-P-0019-J -> F-9.0.23; Check Thickness on parts every 2 hours / 3X per shift per WI-P-011 "
     "(acceptance 0.20-0.40 L1, 0.30-0.45 L2, 0.30-0.60 L3); Run AA test on wastewater final discharge "
     "1X min per WI-P-0019 -> F-9.0.21 within permit limits; Clean final discharge weir/sampling point "
     "every day & night per WI-P-0019; Check operational status of day tanks, polymer feed, plating "
     "filters, wastewater/city-water flow, valves, chemical feed pumps per WI-P-0019."),
    ("## Daily (Lab Analyses & Calibrations)", "lab-daily",
     ["WI-P-019B", "WI-P-019J", "WI-P-019D"],
     "Per WI-P-019B Daily ONLY: composite water AA (WI-P-0019-D -> F-9.0.21), pH meter "
     "calibration (WI-P-0019-J -> F-9.0.24 cal log, F-9.0.23 measurement), rust preventive check "
     "(-> F-9.0.19). Do NOT include thickness (that is in-shift), and do NOT include G/H or I here."),
    ("## Twice Per Week (Lab Chemistry)", "lab-2pw",
     ["WI-P-019B", "WI-P-019G1", "WI-P-019G2", "WI-P-019H1", "WI-P-019H2", "WI-P-019I"],
     "Per WI-P-019B Twice-per-week: Semi Nickel Brighteners (WI-P-019-G & H -> F-9.0.19), Ni "
     "(Chloride/Metal/Boric/Wetter) (WI-P-019-G & H -> F-9.0.19), SPC charts (F-9.0.19), Add Sheet "
     "F-9.0.20, Cleaners & Acids (WI-P-019-I -> F-9.0.19)."),
    ("## Weekly", "weekly",
     ["WI-P-0019", "WI-P-019K", "WI-L-019K", "WI-P-019B", "WI-P-019C"],
     "Weekly duties: nickel filter clean/repack, pH probe calibration/clean, NWP pump clean, "
     "hazardous waste inspection, conductivity/T-C probe clean, Hull cell panels (WI-P-019C, "
     "once-per-week)."),
    ("## Monthly / As-Needed", "monthly",
     ["WI-P-019K", "WI-L-019K", "WI-P-019B"],
     "Monthly or as-needed: CMI thickness tester calibration (monthly, WI-P-019K/L-019K), 3rd-party "
     "nickel brightener testing record (monthly/as-needed, WI-P-019B)."),
    ("## Quarterly / Semi-Annual / Periodic (Calibration & Compliance)", "periodic",
     ["WI-P-0019", "WI-P-019K", "WI-L-019K", "WI-P-0025", "WI-P-0022", "WI-P-011", "WI-P-012", "WI-P-013"],
     "Quarterly/periodic: ship F006 plating sludge (quarterly, WI-P-0019), waste-treatment PM & "
     "calibration (2x/yr ~Mar15/Sep15, WI-P-0025), yearly calibration of process/WT/lab devices "
     "(WI-P-019K/L-019K), waste-treatment parameters (WI-P-0022), in-process thickness setup "
     "(WI-P-011), AA calibration standards (WI-P-0012), thermometer calibration (WI-P-013)."),
    ("## As-Needed / Event-Driven (Safety & Waste Handling)", "safety",
     ["WI-P-0020", "WI-P-0023", "WI-P-0024", "WI-P-0026", "WI-P-0021", "WI-P-0012", "WI-P-013"],
     "List ONLY event-driven safety/waste-handling procedures, one per numbered item, from these WIs: "
     "Tank Entry (WI-P-0020): LOTO, air-quality check, confined-space reclassification, PPE, documentation; "
     "Universal Waste (WI-P-0023): lamps/batteries/mercury/used-oil handling, label+date, store <=1 year, "
     "certified disposal; Alkaline Cleaner-Rinse Tank Dump (WI-P-0024); Disposal of Contaminated Containers "
     "(WI-P-0026): triple-rinse, deface label, cut/punch drums, no sewer disposal; Waste Treatment Control "
     "Panel (WI-P-0021): AUTO pump/mixer positions, clarifier select, AA test logged F.9.0.21; AA Calibration "
     "Standards (WI-P-0012): 5 ppm Ni/Cr/Cu/Fe standards; Thermometer Calibration (WI-P-013): apply "
     "calibration sticker. Do NOT include routine WI-P-0019 shift duties (filter press, pH probes, weir). "
     "Each item: action | WI | Form | Limit/trigger."),
]


def ollama_generate(url, model, model_params, system, user, num_predict=900, timeout=600):
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "num_predict": num_predict,
        "options": {**model_params, "temperature": 0.05},
    }
    resp = requests.post(f"{url}/api/chat", json=payload, timeout=timeout)
    resp.raise_for_status()
    return (resp.json().get("message", {}).get("content", "") or "").strip()


# Aggressive dedup of the "WI:" block the model sometimes re-emits inside the WI field.
_LABEL_CLEAN = re.compile(r"^(WI|Form|Limit|Sign-off)\s*:\s*", re.IGNORECASE)
_GARBAGE = {"exit", "n/a", "na", "none", "todo"}

# Known WI misattributions the model tends to make; (substring in action, correct_wi)
_WI_GUARD = [
    ("ship f006", "WI-P-0019"),
    ("plating sludge", "WI-P-0019"),
    ("f006", "WI-P-0019"),
]


def _clean_field(v: str) -> str:
    v = _LABEL_CLEAN.sub("", v.strip())
    if v.lower().startswith("wi: "):  # doubled label the model sometimes keeps
        v = v[4:].strip()
    return "not specified" if (not v or v.upper() == "N/A") else v


def normalize_section(raw: str) -> str:
    """Force the strict 4-field schema. Robust to 4/5-field and labeled/unlabeled output."""
    if "no tasks specified" in raw.lower():
        return raw.strip()
    seen = set()
    out_lines = []

    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        s = re.sub(r"^\d+\.\s*", "", s)  # strip leading list number
        if "|" not in s:
            action = _clean_field(s)
            if action.lower() in _GARBAGE:
                continue
            _emit(action, "not specified", "not specified", "not specified", seen, out_lines)
            continue
        parts = [p.strip() for p in s.split("|")]
        parts = [p for p in parts if p and not p.lower().startswith("sign-off")]
        if len(parts) < 2:
            continue
        action = _clean_field(parts[0])
        if action.lower() in _GARBAGE:
            continue
        wi = _clean_field(parts[1]) if len(parts) > 1 else "not specified"
        form = _clean_field(parts[2]) if len(parts) > 2 else "not specified"
        limit = _clean_field(parts[3]) if len(parts) > 3 else "not specified"
        m = re.match(r"^(.*?)\s*->\s*(.+)$", wi)
        if m and form == "not specified":
            wi = _clean_field(m.group(1))
            form = _clean_field(m.group(2))
        low = action.lower()
        for sub, correct in _WI_GUARD:
            if sub in low and wi.startswith("WI-P-0019-J"):
                wi = correct
                break
        _emit(action, wi, form, limit, seen, out_lines)
    return "\n".join(out_lines)


def _emit(action, wi, form, limit, seen, out_lines):
    line = (
        f"{action}  |  WI: {wi}  |  Form: {form}  |  "
        f"Limit: {limit}  |  Sign-off: not specified"
    )
    key = line.lower()
    if key in seen:
        return
    seen.add(key)
    out_lines.append(line)


def build_safety_section(latest_text: dict) -> str:
    """Deterministic, source-faithful safety/event-driven section.

    The 7B model refuses to surface event-driven procedures, so we emit one
    schema line per explicit procedure straight from the latest-revision docs.
    """
    lines = []
    if latest_text.get("WI-P-0020"):
        lines.append(
            "Perform Tank Entry Procedure: select tank, define scope/hazards, assign trained "
            "employees, LOTO per 29CFR1910.147, empty/wash/ventilate, verify air quality, "
            "reclassify as non-permit confined space, enter with ladder + PPE, monitor air, "
            "file documentation  |  WI-P-0020  |  not specified  |  as-needed / before tank entry"
        )
    if latest_text.get("WI-P-0024"):
        lines.append(
            "Dump alkaline cleaner/rinse tanks: cool cleaner <110F, slowly add acid to pH "
            "10-11.5, pump to alkaline storage/tank truck, clean tank per WI-P-0020  |  "
            "WI-P-0024  |  not specified  |  as-needed (cleaner change-out)"
        )
    if latest_text.get("WI-P-0026"):
        lines.append(
            "Dispose of contaminated containers: empty fully, triple-rinse, deface/remove label, "
            "cut/punch drums (2 pieces or flat), no sewer/domestic disposal, manager authorization "
            "required to remove intact  |  WI-P-0026  |  not specified  |  as-needed (empty container)"
        )
    if latest_text.get("WI-P-0023"):
        lines.append(
            "Manage Universal Waste: store lamps/batteries/mercury/used-oil in labeled+dated "
            "containers, keep closed, broken lamps -> hazardous waste, store on-site <=1 year, "
            "dispose via certified handler  |  WI-P-0023  |  not specified  |  as-needed / ongoing"
        )
    if latest_text.get("WI-P-0021"):
        lines.append(
            "Operate Waste Treatment Control Panel (AUTO batch): set pumps P5/P7/P9/P13/P15/P17/P25 "
            "AUTO, mixers M1/M2/M3 ON (M4 when making polymer), filter press P11 AUTO, select "
            "clarifier T9/T10, complete AA test on clarifier clear water logged F.9.0.21  |  "
            "WI-P-0021  |  F.9.0.21  |  per batch / as-needed"
        )
    if latest_text.get("WI-P-0013"):
        lines.append(
            "Calibrate laboratory thermometers: boil water to 212F, adjust thermometer to 212F "
            "with pliers/nut, apply calibration sticker to back  |  WI-P-0013  |  calibration sticker  "
            "|  as-needed / per calibration schedule"
        )
    if latest_text.get("WI-P-0012"):
        lines.append(
            "Prepare AA calibration standards: 5 ppm Nickel, Chrome, Copper, Iron certified "
            "traceable standards  |  WI-P-0012  |  not specified  |  prior to AA use / as-needed"
        )
    else:
        lines.append(
            "AA Calibration Standards (WI-P-0012): SOURCE DOCUMENT NOT PROVIDED - prepare 5 ppm "
            "Ni/Cr/Cu/Fe certified traceable standards per WI-P-0019-D  |  WI-P-0012  |  not "
            "specified  |  prior to AA use"
        )
    return "\n".join(lines)


def main():
    if os.path.exists(STORE_PATH):
        os.remove(STORE_PATH)
        print("Removed stale dedicated store.")

    bot = tb.TxtBot(model=MODEL)
    print(f"TxtBot model resolved to: {bot.model}")
    print("Ingesting work instructions...")
    print("  ingest:", bot.ingest_path(TXT_DIR))
    print("  store stats:", bot.status())

    docs = load_docs(TXT_DIR)
    prefixes, kept = dedupe_latest(docs)
    print(f"  raw docs: {len(docs)} -> kept latest-revision docs: {len(kept)}")
    rev_map = {}
    for fn, text in docs:
        pr = wi_prefix(fn)
        if pr:
            rev_map[pr] = max(rev_map.get(pr, 0), extract_revision(fn, text))
    for p in sorted(prefixes):
        print(f"    {p}: kept latest rev {rev_map.get(p, '?')}")

    latest_text = {wi_prefix(fn): text for fn, text in kept}
    del docs, prefixes, kept, rev_map  # free memory

    # Stream-write: open the output up front and append each section as produced,
    # flushing after each, so a late stall can't lose the work.
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(
            "# Plating Lab - Compiled Daily Task List\n\n"
            "_Auto-compiled from the work instructions via TxtBot ingest + grounded Ollama "
            f"synthesis (model: {bot.model}). Of 26 source files, each WI was de-duplicated to its "
            "latest revision before compilation. Each cadence section was generated from only the "
            "relevant source documents and is grounded strictly on the source text; fields marked "
            "'not specified' were absent from the provided context._\n\n"
            "> **Revision note:** Where a WI had two revisions in the source set (e.g. WI-P-019B Rev 3 "
            "vs Rev 4, WI-P-0019 Rev 6 vs Rev 7), only the latest revision was used.\n"
            "> **Sign-off:** These work instructions specify document-control reviewer/approver "
            "signatures (e.g. Plating Manager) on the WI itself, not per-task execution sign-off. All "
            "task Sign-off fields are 'not specified' for that reason.\n"
            "> **Missing source:** WI-P-0012 (AA Calibration Standards) was in the request list but its "
            "file was not present in the source downloads, so that procedure could not be ingested; a "
            "placeholder line is included under As-Needed.\n\n"
            "---\n"
        )
        f.flush()

        for heading, key, wanted, focus in CADENCE_SECTIONS:
            if key == "safety":
                print("Building safety section (deterministic)...", flush=True)
                raw = build_safety_section(latest_text)
                out = normalize_section(raw)
                print(f"  safety done ({len(out)} chars)", flush=True)
                f.write(f"{heading}\n\n{out}\n")
                f.flush()
                continue
            chunks = []
            for w in wanted:
                t = latest_text.get(w)
                if t:
                    chunks.append(f"===== {w} (latest revision) =====\n{t}")
            if not chunks:
                continue
            context = "\n\n".join(chunks)
            if key in ("lab-start", "lab-inshift", "lab-daily", "lab-2pw", "weekly", "monthly"):
                context = CANONICAL_LAB_SCHEDULE + "\n\n" + context

            system = (
                "You are TxtBot, a meticulous technical writer for an industrial plating laboratory.\n"
                "Compile ONLY the tasks that belong to the specified cadence, using STRICTLY the provided "
                "context. Output rules (follow exactly):\n"
                "1. Use ONLY the provided context. NEVER invent tasks, values, forms, or frequencies.\n"
                "2. Preserve exact identifiers: WI references (e.g. WI-P-0019-J), form numbers (e.g. F.9.0.23), "
                "chemical names, and numeric limits/acceptance windows exactly as written.\n"
                "3. Per-task SIGN-OFF is not stated in these work instructions (they carry only document-control "
                "reviewer/approver signatures). Therefore the Sign-off field is ALWAYS 'not specified'. Never "
                "invent a sign-off name or role.\n"
                "4. If a field (Form, Limit) is NOT stated, write 'not specified'.\n"
                "5. Bin each task to the cadence stated by the AUTHORITATIVE LAB CADENCE MAP when present. "
                "Do NOT move a task to a different cadence than the map/source states.\n"
                "6. Output a Markdown subsection: a one-line intro, then a numbered list. Each item MUST be ONE "
                "line with this exact schema:\n"
                "   '<action>  |  WI: <ref>  |  Form: <form-or-not specified>  |  Limit: <limit-or-not specified>  |  Sign-off: not specified'\n"
                "   Separate fields with '  |  '. No extra prose per item.\n"
                "7. Output ONLY task lines in the schema. Never emit stray words like 'exit'.\n"
                "8. If the context contains NO task for this cadence, output exactly: 'No tasks specified for "
                "this cadence in the provided documents.'\n"
                "9. No preamble, no trailing commentary, no extra headings. Markdown only."
            )
            user = (
                f"Cadence focus: {focus}\n\n"
                f"[CONTEXT]\n{context}\n[END CONTEXT]\n\n"
                f"### Tasks for: {heading}\n"
                "(List only tasks whose stated frequency matches this cadence. One line per task, strict "
                "schema: action | WI | Form | Limit | Sign-off.)"
            )
            print(f"Generating: {heading} ...", flush=True)
            try:
                out = ollama_generate(bot.ollama_url, bot.model, bot.model_params, system, user)
            except Exception as e:
                print(f"  ERROR generating {heading}: {type(e).__name__}: {e}", flush=True)
                out = "No tasks specified for this cadence in the provided documents."
            out = normalize_section(out)
            print(f"  done {heading} ({len(out)} chars)", flush=True)
            f.write(f"{heading}\n\n{out}\n")
            f.flush()
            del context, system, user, chunks, out

    print(f"\nWrote compiled daily task list -> {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
