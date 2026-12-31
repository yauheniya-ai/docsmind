"""Build the NIST SP 800-53 Rev 4 -> Rev 5 gold standard from NIST's comparison workbook.

The workbook (MITRE for NIST, one row per Rev 5 control or enhancement, including the unchanged ones) is the
changelog.  This script maps it onto the docsmind gold schema by rule and adds an independent text check against
the two PDFs.  It contains no NIST text: it reads data/ and writes data/.

    python build_nist_gold.py [data_dir]       # default: evaluation/data

Rules (Nature is judged apart from the deltas):
  New base control / enhancement        -> New       compliance delta: the new requirement, binding Normative
  Withdrawn, "Incorporated into ..."    -> Removed   compliance delta: the requirement is gone / merged
  Withdrawn, "Moved to ..."             -> Relocated compliance "No change", binding Unchanged
  Y (more than editorial), changed      -> Modified
        control text / parameter / baseline allocation  -> compliance delta, binding Normative
        title or discussion only                        -> compliance "No change", binding Informative
  N with listed changes (wording, title, discussion)    -> Editorial  (No change / Unchanged)
  N without changes                                     -> Unchanged  (no deltas)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

HERE = Path(__file__).resolve().parent
COLUMNS = [
    "Clause (Current)", "Clause (Previous)", "Nature of Change", "Description of Change",
    "Compliance Requirement Delta", "Binding Delta", "Source", "Notes",
]
UNCHANGED_MIN_SIMILARITY = 0.97  # below this the text counts as reworded, not unchanged
RELOCATED_MIN_SIMILARITY = 0.9  # moved controls whose statement is at least this similar count as Relocated

# Rows checked by hand against both PDFs (statement text of Rev 4 and Rev 5).  Own wording, no NIST text.
MODIFIED = {  # id -> what the implementer must do differently
    "IA-2": "Processes acting on behalf of users are no longer themselves identified and authenticated; the users' identification must be associated with those processes.",
    "IA-2(5)": "Condition widened from group authenticators to shared accounts or authenticators, and individual authentication must happen before access is granted.",
    "AU-8": "Accepted time stamp forms are now explicit: UTC, a fixed offset from UTC, or the offset carried in the time stamp (Rev 4: mappable to UTC/GMT).",
    "IA-5(7)": "Scope widened: no unencrypted static authenticators in any static storage (Rev 4 named applications, access scripts and function keys).",
    "IR-3": "The requirement to document the test results is no longer in the control text.",
    "CA-8(2)": "The organization-defined rules of engagement parameter is replaced by 'applicable' rules of engagement.",
    "AC-3(3)": "Scope changed from all subjects and objects within the system boundary to the covered subjects and objects the policy specifies.",
    "AU-10": "Obligation reframed from protecting against false denial to providing irrefutable evidence that the action was performed.",
    "SC-12(2)": "Key management technology must now be FIPS-validated (Rev 4: FIPS-compliant).",
    "SI-3(6)": "The test case no longer has to be non-spreading; any known benign code may be introduced.",
    "AC-9(1)": "Notification limited to logon; the 'access' alternative is removed.",
    "AC-9(2)": "Notification is tied to successful logon, and the selection is limited to logons (no accesses).",
    "AC-9(3)": "Notification of account changes now happens upon successful logon.",
    "CP-2(3)": "A selection is added: plan the resumption of all or only essential mission and business functions.",
    "AU-3": "Audit records must also identify objects or entities associated with the event.",
    "CM-3": "Types of changes must also be documented, and impact analyses must cover privacy as well as security.",
    "PM-15": "Contact with security groups now also covers privacy communities, and training and practices cover privacy as well as security.",
    "MP-4": "Protection until destruction or sanitization is limited to the media types defined in part a (Rev 4: all system media).",
    "IA-3(3)": "The lease-standardization obligation applies only where addresses are allocated dynamically.",
    "AC-4(14)": "Policy filters may now be security or privacy policy filters (Rev 4: security only).",
    "AC-4(15)": "Transfers are now governed by the security or privacy policy (Rev 4: security policy only).",
    "PM-14": "Testing, training and monitoring plans must now cover privacy as well as security.",
    "IA-4(1)": "The prohibition is no longer limited to identifiers that match public email account identifiers; it covers individual accounts generally.",
    "AC-9": "Notification applies to logon only; the 'access' alternative is removed.",
    "SA-9(1)": "The risk assessment before acquisition covers information security services generally, not only dedicated ones.",
    "AC-23": "Protection is aimed at unauthorized data mining, and the 'adequately' qualifier is dropped.",
    "AC-17(9)": "The capability to disconnect or disable remote access no longer has to act expeditiously.",
    "PE-11": "The uninterruptible power supply is no longer limited to a short-term one.",
    "AU-10(3)": "Reviewer/releaser identity no longer required in the chain of custody, only credentials.",
}
EDITORIAL = {  # checked: wording, imperative mood or list structure only
    "IA-5(2)", "IA-4(6)", "SC-25", "SI-4(20)", "SI-16", "SI-10", "SC-5(1)", "MA-4(7)", "IR-4(3)", "SC-34", "AU-4(1)",
    "CM-3(5)", "SI-7(15)", "PE-2(2)", "AC-6(8)", "SC-38", "PE-13", "SI-10(2)", "AC-2(9)", "SI-7(16)", "MA-4(5)",
    "PE-6(1)", "CM-3(2)", "PM-16", "SA-11(5)", "SA-11(7)", "IA-2(12)", "AU-12",
    "SI-4(11)", "SC-12", "AU-5(3)", "CM-5", "AC-7(2)", "AU-16(1)", "SI-4(7)", "SI-4(1)", "IR-9(3)", "SC-23(3)", "SI-7(5)",
    "CP-4", "MP-6(7)", "SC-37(1)", "SC-7(22)", "AC-6", "RA-5(10)", "SC-28", "SC-5(2)", "IA-3", "CM-11", "RA-5(5)",
    "CM-10(1)", "IR-4(9)", "AU-6(9)", "CM-5(4)", "SI-2(6)", "AC-6(9)", "PS-2", "SC-3", "SI-7(3)", "AU-16(2)",
    "PS-7", "SC-18(5)", "SI-7(6)", "CP-9(3)", "AC-18(3)", "AC-8", "RA-5(2)", "CP-8", "CM-10", "AC-17(2)", "AC-20(4)", "AC-21(2)", "AC-25", "AC-3(7)", "CA-8", "CP-9(1)", "SA-10(2)", "CA-7(3)", "PE-6", "CP-6(1)", "PE-3(4)", "PM-12", "SI-10(4)", "PE-6(4)", "AU-9(5)", "CP-3(1)", "IA-4(4)", "PE-2(1)", "PM-2", "PE-12", "AU-12(2)", "IR-4(10)", "IR-4(5)", "PS-3(1)", "SA-11(6)", "AU-6(7)", "AC-18(1)", "AU-11(1)", "CM-8(6)", "MP-2", "SC-23(5)", "SC-40(1)", "MA-5(4)", "MA-5(1)", "AC-3", "AC-4(9)", "CP-2(2)", "CP-6(2)", "IA-5(6)", "PS-3(3)", "SC-31(3)", "SC-40(4)", "SC-7(8)", "CM-2(6)", "CP-4(4)", "CP-8(2)", "CP-9(2)", "SI-4(15)", "SA-10(1)", "AU-11", "AT-3(1)", "AU-16", "SA-17(6)", "SA-4(10)", "AT-3(2)", "SA-15(6)", "SC-18(2)", "SI-4(19)", "SC-40(3)", "AU-6(6)", "MA-5(5)", "PE-18", "SA-17(7)", "SC-42(1)", "SC-4(2)", "SI-13(1)", "CP-13", "IR-4(8)", "SA-11(1)", "SA-11(8)", "MA-4(4)", "MP-6(3)", "CP-9(6)", "PE-3(1)",
    "MA-4", "CM-8(4)", "SI-8", "AC-2(2)", "AC-6(6)", "CM-5(6)", "MP-7(2)", "SC-8(4)", "MA-5", "AC-3(4)", "SA-10(5)", "AU-10(2)", "CM-8(7)", "PE-9(2)", "SC-4", "SC-7(3)", "SA-4(1)", "MA-5(2)", "IR-7(2)", "SI-10(5)", "SI-5", "PS-3(2)", "AC-4(13)", "IA-10", "MA-5(3)", "PS-6", "AU-5(1)", "AC-4(12)", "AC-4(22)", "CP-2(1)", "IA-5(13)", "PE-19", "SC-7(15)", "SC-8", "AU-6(8)", "AC-3(2)", "AC-4", "AU-10(1)", "IA-2(10)",
    "IA-3(4)", "SI-4(22)", "AC-3(9)", "SC-3(1)", "SC-39", "SI-7(2)", "AC-6(7)", "AU-3(1)", "AU-6(3)", "CM-5(5)", "CP-7(6)", "SC-7(9)", "SC-8(3)", "SC-7(19)", "CM-7(5)", "AU-9(1)", "CM-7(4)", "CP-11", "CP-8(5)", "PE-13(4)", "SC-7(11)", "CP-8(1)", "PE-19(1)", "PL-8(2)", "AC-14", "PE-12(1)", "PE-13(1)", "SI-4(14)", "AC-2(5)", "MP-5", "IA-5(14)", "AC-11(1)", "AC-2(12)", "CM-8(1)", "SA-11(4)", "SI-2", "AU-10(4)", "MP-3", "AC-22", "MP-6(2)",
    "AU-9(4)", "SC-7(21)", "SI-4(5)", "CA-5", "AU-13(2)", "IR-4(6)", "IR-9(2)", "SC-39(1)", "IA-5(12)", "IA-8", "RA-6", "SC-2",
}


def clean(v) -> str:
    return re.sub(r"[ \t\xa0]+", " ", str(v or "")).replace("_x000D_", "").strip()


def elements(cell) -> list[str]:
    return [clean(x) for x in str(cell or "").split("\n") if clean(x)]


def classify(row: dict) -> dict:
    """Map one workbook row to the gold labels."""
    el = [e.lower() for e in row["elements"]]
    details = row["details"]
    new = any(e.startswith("new ") for e in el)
    withdrawn = any(e.startswith("withdrawn") for e in el)
    text_change = any(k in e for e in el for k in ("control text", "parameter", "adds text", "removes control"))
    baseline = any(e.startswith("adds to") for e in el)
    other = any(e not in ("n",) for e in el)

    if new:
        label = "New control" if "base" in " ".join(el) else "New control enhancement"
        return {"nature": "New", "compliance": f"{label} added in Rev 5: {row['title']}.", "binding": "Normative"}
    if withdrawn:
        if re.search(r"\bmoved to\b", details, re.IGNORECASE):
            return {"nature": "Relocated", "compliance": "No change", "binding": "Unchanged"}
        return {"nature": "Removed", "compliance": f"Requirement withdrawn in Rev 5. {details}".strip(), "binding": "Normative"}
    if not other:
        return {"nature": "Unchanged", "compliance": "", "binding": ""}
    if row["more_than_editorial"]:
        if text_change or baseline:
            return {"nature": "Modified", "compliance": details or "Control text or baseline allocation changed.",
                        "binding": "Normative"}
        return {"nature": "Modified", "compliance": "No change", "binding": "Informative"}
    return {"nature": "Editorial", "compliance": "No change", "binding": "Unchanged"}


def load_workbook_rows(path: Path) -> list[dict]:
    ws = openpyxl.load_workbook(path, read_only=True)["Rev4 Rev5 Compared"]
    out = []
    for r in list(ws.iter_rows(values_only=True))[2:]:
        if not r[0]:
            continue
        out.append({
            "id": clean(r[0]), "title": clean(r[1]), "more_than_editorial": clean(r[6]).upper() == "Y",
            "elements": elements(r[7]), "details": clean(r[8]).replace("\n", "; "),
        })
    return out


def main(data: Path) -> None:
    rows = load_workbook_rows(data / "sp800-53r4-to-r5-comparison-workbook.xlsx")
    seg_path = data / "nist_segments.json"
    sys.path.insert(0, str(HERE))
    import nist_control_diff as ncd
    if not seg_path.exists():
        r4 = ncd.segment(str(data / "NIST.SP.800-53r4.pdf"), 160, 463)
        r5 = ncd.segment(str(data / "NIST.SP.800-53r5.pdf"), 40, 460)
        seg_path.write_text(json.dumps({"r4": r4, "r5": r5}))
    seg = json.loads(seg_path.read_text())

    # A control "moved to X" is the same requirement as the Rev 5 row X (which the workbook lists as new).
    # Merge the pair into one row: Relocated when the statement is (nearly) the same, otherwise Modified.
    moved = {}
    for row in rows:
        m = re.search(r"\bmoved to ([A-Z]{2}-\d+(?:\(\d+\))?)", row["details"], re.IGNORECASE)
        if m and any(e.lower().startswith("withdrawn") for e in row["elements"]):
            moved[m.group(1)] = row["id"]
    rows = [r for r in rows if r["id"] not in moved.values()]

    orange = PatternFill("solid", fgColor="F4B183")

    out = openpyxl.Workbook()
    ws = out.active
    ws.title = "GoldStandard"
    ws.append(COLUMNS)
    queue = []
    for row in rows:
        lab = classify(row)
        cur = prev = row["id"]
        note = ""
        if row["id"] in moved:
            prev = moved[row["id"]]
            a, b = seg["r4"].get(prev), seg["r5"].get(row["id"])
            ratio = ncd.similarity(a["statement"], b["statement"]) if a and b else 0
            note = f"Moved from {prev} (statement similarity {ratio:.2f})."
            if ratio >= RELOCATED_MIN_SIMILARITY:
                lab = {"nature": "Relocated", "compliance": "No change", "binding": "Unchanged"}
            else:
                lab = {"nature": "Modified", "compliance": f"Moved from {prev} and rewritten: {row['details']}".strip(),
                           "binding": "Normative"}
        elif lab["nature"] == "New":
            prev = "-"
        elif lab["nature"] == "Removed":
            cur = "-"
        desc = "; ".join(e for e in row["elements"] if e != "N") or "No change"
        if row["details"]:
            desc += ". " + row["details"]
        # independent check: statement text differs although the workbook says wording only / unchanged
        a, b = seg["r4"].get(row["id"]), seg["r5"].get(row["id"])
        flag = ""
        if a and b and lab["nature"] in ("Unchanged", "Editorial"):  # queue: statement differs
            ratio = ncd.similarity(a["statement"], b["statement"])
            if ratio < 0.97:
                flag = f"statement similarity {ratio:.2f}"
        source = "changelog"
        if a and b and lab["nature"] == "Unchanged":
            sim = lambda k, a=a, b=b: ncd.similarity(a[k], b[k])
            if min(sim("statement"), sim("discussion")) < UNCHANGED_MIN_SIMILARITY:
                # the workbook lists no change, but the text was reworded: Editorial, found by text analysis
                lab = {"nature": "Editorial", "compliance": "No change", "binding": "Unchanged"}
                source = "text_analysis"
                desc = f"Reworded (statement similarity {sim('statement'):.2f}, discussion {sim('discussion'):.2f}); the workbook lists no change."
        if flag:
            queue.append((row["id"], lab["nature"], flag))
            note = "CHECK: " + flag
        if row["id"] in MODIFIED:
            lab = {"nature": "Modified", "compliance": MODIFIED[row["id"]], "binding": "Normative"}
            source, desc = "text_analysis", "Statement changed in substance; the workbook lists wording only. " + MODIFIED[row["id"]]
            note = "Checked against both PDFs."
        elif row["id"] in EDITORIAL and lab["nature"] == "Editorial":
            note = "Checked against both PDFs: wording or structure only."
            flag = ""
        # rows where the workbook and the text diff disagree are decided by a human, never by a model
        if flag and lab["nature"] == "Editorial" and source == "changelog" and not note.startswith("Checked"):
            note = f"[VERIFY] Workbook: wording only; the statement differs ({flag}). Did the obligation change?"
        ws.append([cur, prev, lab["nature"], desc, lab["compliance"], lab["binding"], source, note])
        if note.startswith("[VERIFY]"):
            for c in ws[ws.max_row]:
                c.fill = orange
    for c in ws[1]:
        c.fill = PatternFill()
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="D9D9D9")
    for col, w in zip("ABCDEFGH", (14, 14, 14, 90, 70, 14, 14, 40)):
        ws.column_dimensions[col].width = w
    for r in ws.iter_rows(min_row=2):
        for c in r:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    out.save(data / "NIST_SP800-53_r4_to_r5_GoldStandard.xlsx")
    (data / "nist_check_queue.json").write_text(json.dumps(queue))
    from collections import Counter
    print(len(rows), "rows;", Counter(c.value for c in ws["C"][1:]), "; to check:", len(queue))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "data")
