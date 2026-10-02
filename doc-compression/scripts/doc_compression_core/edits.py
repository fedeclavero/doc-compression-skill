"""Apply anchored edits; validate the human/agent review separately from provenance."""
from __future__ import annotations

import json
import re

from .document import inventory, parse, protected_spans, sha, words

CHECKS = ("claims_and_definitions", "conditions_and_attribution", "examples_and_dependencies", "grammar_and_cohesion")
GLOBAL_CHECKS = ("coverage", "argument_order", "cross_references", "reading_comprehension")


class ValidationError(ValueError):
    pass


def object_hash(value: dict) -> str:
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def apply_plan(source: str, plan: dict) -> tuple[str, dict]:
    if plan.get("schema_version") != 1 or plan.get("source_sha256") != sha(source):
        raise ValidationError("Plan version or source hash mismatch. Rebuild the plan from this source.")
    blocks = {b.id: b for b in parse(source)}
    edits = plan.get("edits")
    if not isinstance(edits, list):
        raise ValidationError("edits must be a list.")
    changes = []
    changed_ids = set()
    for edit in edits:
        if not isinstance(edit, dict) or edit.get("block_id") not in blocks:
            raise ValidationError("Unknown block in edit.")
        b = blocks[edit["block_id"]]
        a, z = edit.get("start"), edit.get("end")
        if type(a) is not int or type(z) is not int or not 0 <= a < z <= len(b.text):
            raise ValidationError(f"Invalid character range in {b.id}.")
        if edit.get("expected") != b.text[a:z]:
            raise ValidationError(f"Anchor mismatch in {b.id}: expected must match the source exactly.")
        if not isinstance(edit.get("reason"), str) or not edit["reason"].strip():
            raise ValidationError("Every edit needs a reason tied to the source.")
        for span in protected_spans(b):
            if a < span["end"] and span["start"] < z:
                raise ValidationError(f"Edit overlaps protected {span['kind']} in {b.id}; keep the original fragment.")
        kind = edit.get("kind", "delete")
        replacement = edit.get("replacement", "")
        if not isinstance(replacement, str):
            raise ValidationError("replacement must be text.")
        if kind == "delete":
            if replacement:
                raise ValidationError("Deletion cannot insert text.")
        elif kind == "capitalization":
            if len(replacement) != len(b.text[a:z]) or replacement.casefold() != b.text[a:z].casefold():
                raise ValidationError("Capitalization repair may only change case.")
        elif kind == "punctuation":
            if not re.fullmatch(r"[\s,.;:!?—–-]*", b.text[a:z] + replacement):
                raise ValidationError("Punctuation repair may only change punctuation or whitespace.")
        elif kind == "agreement":
            if not 1 <= words(replacement) <= 3 or words(b.text[a:z]) != words(replacement):
                raise ValidationError("Agreement repair is limited to 1–3 corresponding words and requires review.")
        elif kind == "antecedent":
            origin = edit.get("antecedent_source", {})
            oa, oz = origin.get("start"), origin.get("end")
            if type(oa) is not int or type(oz) is not int or not 0 <= oa < oz <= len(source) or source[oa:oz] != replacement:
                raise ValidationError("Antecedent replacement needs exact absolute source offsets.")
            if not 1 <= words(b.text[a:z]) <= 3 or not 1 <= words(replacement) <= 12:
                raise ValidationError("Antecedent repair must remain local.")
        else:
            raise ValidationError(f"Unsupported edit kind: {kind}")
        changes.append((b.start + a, b.start + z, replacement, edit))
        changed_ids.add(b.id)
    changes.sort(key=lambda c: (c[0], c[1]))
    for first, second in zip(changes, changes[1:]):
        if first[1] > second[0]:
            raise ValidationError("Edits overlap. All offsets refer to the unchanged source.")
    chunks, cursor = [], 0
    for a, z, replacement, _ in changes:
        chunks.extend((source[cursor:a], replacement))
        cursor = z
    chunks.append(source[cursor:])
    output = "".join(chunks)
    if not words(output):
        raise ValidationError("The result has no readable content.")
    if words(output) > words(source):
        raise ValidationError("The result grew. Restore the original sentence instead.")
    # A newly created title, code fence or table is a structural change, even
    # when every surviving character came from the source.
    original_structure = [(b.kind, b.text) for b in blocks.values() if b.protected and b.kind != "spacing"]
    result_structure = [(b.kind, b.text) for b in parse(output) if b.protected and b.kind != "spacing"]
    if original_structure != result_structure:
        raise ValidationError("The edits changed document structure. Restore the affected boundary.")
    report = {
        "schema_version": 1, "source_sha256": sha(source), "output_sha256": sha(output),
        "plan_sha256": object_hash(plan), "provenance": "verified_anchored_edits",
        "semantic_status": "review_required" if changes else "unchanged",
        "changed_blocks": sorted(changed_ids), "edit_count": len(changes),
        "repair_count": sum(e.get("kind", "delete") != "delete" for *_, e in changes),
        "original_words": words(source), "compressed_words": words(output),
        "retained_percent": round(words(output) / words(source) * 100, 2),
    }
    return output, report


def review_template(source: str, plan: dict, report: dict) -> dict:
    return {
        "schema_version": 1, "source_sha256": sha(source),
        "output_sha256": report["output_sha256"], "plan_sha256": object_hash(plan),
        "reviewer": "", "review_method": "agent_comparison",
        "blocks": [{"block_id": bid, "accepted": False, "checks": {c: False for c in CHECKS},
                    "source_evidence": "", "rationale": ""} for bid in report["changed_blocks"]],
        "global_checks": {c: False for c in GLOBAL_CHECKS},
        "comprehension_checks": [], "limitations": [],
    }


def validate_review(source: str, output: str, plan: dict, report: dict, review: dict) -> dict:
    for key in ("source_sha256", "output_sha256", "plan_sha256"):
        if review.get(key) != report[key]:
            raise ValidationError(f"Stale review: {key} differs. Review the current candidate.")
    if review.get("schema_version") != 1 or not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        raise ValidationError("Review must identify its reviewer and schema version.")
    if review.get("review_method") not in ("agent_comparison", "independent_agent", "human"):
        raise ValidationError("Unknown review method.")
    entries = review.get("blocks", [])
    if not isinstance(entries, list) or any(not isinstance(e, dict) for e in entries):
        raise ValidationError("Review blocks must be a list of objects.")
    ids = [e.get("block_id") for e in entries]
    if sorted(ids) != report["changed_blocks"] or len(ids) != len(set(ids)):
        raise ValidationError("Review must cover every changed block exactly once.")
    blocks = {b.id: b for b in parse(source)}
    for entry in entries:
        if entry.get("accepted") is not True or any(entry.get("checks", {}).get(c) is not True for c in CHECKS):
            raise ValidationError(f"Unresolved semantic or reading issue in {entry['block_id']}.")
        evidence = entry.get("source_evidence", "")
        if not isinstance(evidence, str) or not evidence.strip() or evidence not in blocks[entry["block_id"]].text:
            raise ValidationError("Review evidence must quote the corresponding source block.")
        if not isinstance(entry.get("rationale"), str) or not entry["rationale"].strip():
            raise ValidationError("Review must explain the preserved information, not just mark a checkbox.")
    if any(review.get("global_checks", {}).get(c) is not True for c in GLOBAL_CHECKS):
        raise ValidationError("Global coverage, order, references and comprehension need review.")
    questions = review.get("comprehension_checks")
    if not isinstance(questions, list) or not questions:
        raise ValidationError("At least one source-grounded comprehension check is required.")
    for q in questions:
        if not isinstance(q, dict) or not isinstance(q.get("question"), str) or not q["question"].strip():
            raise ValidationError("Comprehension check needs a question.")
        for key, document in (("source_evidence", source), ("output_evidence", output)):
            evidence = q.get(key, "")
            if not isinstance(evidence, str) or not evidence.strip() or evidence not in document:
                raise ValidationError(f"Comprehension {key} must quote the document.")
        if q.get("equivalent") is not True:
            raise ValidationError("Comprehension check found a loss; restore the affected fragment.")
    return {**report, "semantic_status": "reviewed", "review_method": review["review_method"],
            "reviewer": review["reviewer"], "review_sha256": object_hash(review),
            "limitations": review.get("limitations", []),
            "assurance": "Provenance checked mechanically; meaning and comprehension assessed by the named reviewer, not proven."}


def new_plan(source: str) -> dict:
    return {"schema_version": 1, "source_sha256": sha(source), "edits": []}
