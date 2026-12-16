"""Design trace matrix for a device (ISO 13485 7.3.4, 7.3.6, 7.3.7; IEC 62304 5.1.1 c, 7.3.3).

Rows are design inputs. Each shows the outputs that satisfy it, the verifications of those
outputs and the validations of the input, built from the 'satisfies' and 'verifies' links.
Rejected design records are left out.
"""
from . import workflow as wf
from .models import Record, RecordLink


def build(device) -> dict:
    records = {r.pk: r for r in Record.objects.filter(
        device=device, record_type=wf.DESIGN_CONTROL).exclude(status="rejected")}
    links = RecordLink.objects.filter(source_id__in=records, target_id__in=records,
                                      link_type__in=("satisfies", "verifies"))
    satisfied_by, verified_by = {}, {}
    for link in links:
        index = satisfied_by if link.link_type == "satisfies" else verified_by
        index.setdefault(link.target_id, []).append(records[link.source_id])

    def of(element):
        return sorted((r for r in records.values() if r.design_element == element),
                      key=lambda r: r.ref)

    rows = []
    for inp in of("input"):
        outputs = satisfied_by.get(inp.pk, [])
        out_rows = [{"output": o,
                     "verifications": [v for v in verified_by.get(o.pk, [])
                                       if v.design_element == "verification"]}
                    for o in sorted(outputs, key=lambda r: r.ref)]
        validations = [v for v in verified_by.get(inp.pk, []) if v.design_element == "validation"]
        rows.append({
            "input": inp, "outputs": out_rows, "validations": validations,
            "no_output": not outputs,
            "unverified": [o["output"] for o in out_rows if not o["verifications"]],
            "no_validation": not validations,
        })
    traced_outputs = {o.pk for outs in satisfied_by.values() for o in outs}
    return {
        "rows": rows,
        "orphan_outputs": [o for o in of("output") if o.pk not in traced_outputs],
        "gaps": sum(r["no_output"] + len(r["unverified"]) for r in rows),
    }


def gap_messages(matrix) -> list:
    """Plain-language gaps, for the technical file's completeness checks."""
    out = []
    for row in matrix["rows"]:
        ref = row["input"].ref
        if row["no_output"]:
            out.append(f"Design input {ref} has no design output that satisfies it.")
        for o in row["unverified"]:
            out.append(f"Design output {o.ref} (for {ref}) has no design verification.")
    for o in matrix["orphan_outputs"]:
        out.append(f"Design output {o.ref} is not linked to any design input.")
    return out
