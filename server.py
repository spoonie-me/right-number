#!/usr/bin/env python3
"""Right Number MCP server. The model links numbers to table cells. This code does the arithmetic and the report."""
import html
import os
import re
from pathlib import Path

import safe_files
from check import judge, parse_claims, parse_tables
from mcp_stdio import serve

ROOT = Path(os.environ.get("RIGHT_NUMBER_DIR") or Path(__file__).parent / "demo").expanduser()
MAX_NUMBERS = 60
ORDER = ["DIFFERENT FROM THE CELL", "CHECK BY HAND", "BAD LINK", "NOT SUBMITTED", "NOT LINKED", "SAME AS THE CELL"]


def load(name):
    lines = safe_files.read(ROOT, name).splitlines()
    cells = parse_tables(lines)
    claims, spelled, as_names, unread = parse_claims(lines, cells)
    if len(claims) > MAX_NUMBERS:
        raise ValueError(f"more than {MAX_NUMBERS} numbers in the text. Split the document")
    return claims, cells, spelled, as_names, unread


def list_documents():
    return {"documents": safe_files.listing(ROOT)}


def read_document(name):
    claims, cells, _, _, _ = load(name)
    return {"numbers_in_text": [{"id": k, "written": c["written"], "sentence": c["sentence"]}
                                for k, c in claims.items()],
            "table_cells": [{"id": k, "row": c["row_label"], "column": c["column"], "cell": c["text"],
                             "number": str(c["value"])} for k, c in cells.items()],
            "operations": {"same": "1 cell", "difference": "2 cells", "percent_of": "2 cells: part, whole",
                           "percent_change": "2 cells: new, old", "not_from_a_table": "no cells"}}


def cell_text(value):
    text = html.escape(str(value), quote=False).replace("\n", " ")
    text = re.sub(r"(?i)\bwww\.", "www&#8203;.", text.replace("://", ":&#8203;//"))
    text = text.replace("@", "&#64;&#8203;")
    return re.sub(r"([\\`*_\[\]|!~])", r"\\\1", text)


def check_numbers(name, links):
    claims, cells, spelled, as_names, unread = load(name)
    chosen, problems = {}, []
    for link in links:
        number = link["number"]
        if number not in claims:
            problems.append(f"no number with id {number}")
        elif number in chosen:
            problems.append(f"{number} was linked twice. The first link is used")
        else:
            chosen[number] = link
    rows = []
    for key, claim in claims.items():
        if key in chosen:
            ids = chosen[key]["cells"]
            verdict, computed, reasons = judge(claim, chosen[key]["operation"], ids, cells, claims)
            shown = "; ".join(f"{cells[i]['row_label']} / {cells[i]['column']} = {cells[i]['text']}"
                              for i in ids if i in cells)
        else:
            verdict, computed, reasons, shown = "NOT SUBMITTED", None, ["the model sent no link for this number"], ""
        rows.append({"id": key, "line": claim["line"], "written": claim["written"], "sentence": claim["sentence"],
                     "verdict": verdict, "table_says": shown, "computed": "" if computed is None else str(computed),
                     "why": ". ".join(reasons)})
    counts = {v: sum(r["verdict"] == v for r in rows) for v in ORDER if any(r["verdict"] == v for r in rows)}
    out = [f"# Right Number: {cell_text(name)}", "",
           "Compares numbers in the text with table cells in the SAME file. An AI model chose which cells to compare, "
           "and it can choose wrong. This does not check that the table is right, and not that a claim is true. "
           "Read every row before changing anything.", "",
           f"Numbers found in the text: {len(rows)}. " + ", ".join(f"{k}: {v}" for k, v in counts.items()), ""]
    for row in sorted(rows, key=lambda r: ORDER.index(r["verdict"])):
        out += [f"## {row['verdict']}: {cell_text(row['written'])} (line {row['line']})", "",
                f"- Text: {cell_text(row['sentence'])}", f"- Table: {cell_text(row['table_says'] or 'no cell linked')}"]
        if row["computed"]:
            out.append(f"- Calculated from the table: {row['computed']}")
        out += [f"- Why: {cell_text(row['why'])}", ""]
    out += ["## Numbers written as words (NOT checked)", ""]
    out += [f"- line {s['line']}: {cell_text(s['sentence'])}" for s in spelled] or ["- none found"]
    out += ["", "## Numbers read as part of a table name (NOT checked)", ""]
    out += [f"- line {s['line']}: {cell_text(s['written'])} in: {cell_text(s['sentence'])}" for s in as_names] or ["- none"]
    out += ["", "## Lines with digits that were NOT fully read (check these yourself)", ""]
    out += [f"- line {s['line']}: {cell_text(s['sentence'])}" for s in unread] or ["- none found"]
    path = safe_files.write_output(ROOT, Path(name).stem + "-" + Path(name).suffix.lstrip(".") + "-numbers.md",
                                   "\n".join(out) + "\n")
    missing = [r["id"] for r in rows if r["verdict"] == "NOT SUBMITTED"]
    warning = ({"INCOMPLETE": f"no link was sent for {missing}. This report replaced any earlier one. "
                              "Call check_numbers again with a link for EVERY number id"} if missing else {})
    return {**warning, "report_saved_to": str(path), "counts": counts, "results": rows, "link_problems": problems,
            "sentences_with_number_words_not_checked": len(spelled),
            "lines_with_digits_not_fully_read": len(unread)}


def obj(properties, required):
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


STRING = {"type": "string"}
LINK = obj({"number": STRING, "operation": STRING, "cells": {"type": "array", "items": STRING}},
           ["number", "operation", "cells"])
TOOLS = {
    "list_documents": {"fn": list_documents, "schema": obj({}, []), "description": "List documents to check."},
    "read_document": {"fn": read_document, "schema": obj({"name": STRING}, ["name"]),
                      "description": "Get every number in the text and every table cell, each with an id."},
    "check_numbers": {
        "fn": check_numbers, "schema": obj({"name": STRING, "links": {"type": "array", "items": LINK}},
                                           ["name", "links"]),
        "description": "For EVERY number id send the operation and the table cell ids. Pick cells by what they are "
                       "about, not because the value looks equal. Always send the complete list."},
}

if __name__ == "__main__":
    serve("right-number", TOOLS)
