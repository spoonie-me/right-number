"""Finds every number and every table cell, and does the arithmetic. No model here."""
import re
from decimal import ROUND_HALF_UP, Decimal

NUMBER_RE = re.compile(r"(?<![\w.,/-])([-−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[-−]?\d+(?:\.\d+)?)(\s?%)?(?![\w/]|[.,]\d)")
SKIP_RE = re.compile(r"^\s*(#|\|)")
LIST_MARKER_RE = re.compile(r"^\s*\d{1,2}[.)]\s+")
WORD_NUMBERS = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|"
                          r"hundred|thousand|million|half|third|quarter|double[ds]?|twice|tripled?)\b", re.I)
VAGUE = re.compile(r"\b(not|no|never|about|around|nearly|almost|over|under|more than|less than|fewer than|at least|"
                   r"at most|up to)\b|n't\b|[<>~≤≥≈]", re.I)
STOPWORDS = set("a an the of in on at to and or with for by per was were is are be had has have than from group "
                "number total rate percent percentage patients people participants adults".split())
# The only words a sentence may add to its row and column names and still get a firm verdict.
FILLER = {"the", "a", "an", "in", "of", "for", "at", "was", "were", "is", "are", "group"}
PLAIN_CELL = re.compile(r"^\**\s*[-\u2212]?(\d{1,3}(,\d{3})+|\d{1,12})(\.\d+)?\s?%?\s*\**$")
OPERATIONS = {"same": 1, "difference": 2, "percent_of": 2, "percent_change": 2}


def to_decimal(text):
    return Decimal(text.replace(",", "").replace("−", "-"))


def unfenced(lines):
    """Blank out fenced code blocks so their examples are not read as text or tables."""
    out, fenced = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
            out.append("")
        else:
            out.append("" if fenced else line)
    return out


def parse_tables(lines):
    """Markdown tables. Cell ids look like T1:r2c1 (row 2 of the body, first value column)."""
    lines = unfenced(lines)
    tables, cells, i = [], {}, 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            split = lambda row: [c.strip() for c in row.strip().strip("|").split("|")]
            header, body, i = split(lines[i]), [], i + 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                body.append(split(lines[i]))
                i += 1
            name = f"T{len(tables) + 1}"
            tables.append(name)
            for r, row in enumerate(body, 1):
                for c in range(1, min(len(row), len(header))):
                    found = [m for m in NUMBER_RE.finditer(row[c]) if len(m.group(1)) <= 18]
                    for k, m in enumerate(found, 1):
                        cell_id = f"{name}:r{r}c{c}" + (f".{k}" if len(found) > 1 else "")
                        percent = bool(m.group(2)) or "%" in header[c] or "%" in row[0]
                        if len(found) > 1:  # "12 (40%)": only the number that carries the sign is a percentage
                            percent = bool(m.group(2))
                        cells[cell_id] = {"table": name, "row": r, "col": c, "row_label": row[0],
                                          "column": header[c], "text": row[c], "value": to_decimal(m.group(1)),
                                          "percent": percent, "several": len(found) > 1}
        else:
            i += 1
    return cells


def sentences(line):
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", line) if s.strip()]


def part_of_a_name(sentence, match, names):
    """'week 12' in the text is a name, not a result, when a table header or row label says 'week 12'."""
    before = re.search(r"([^\W\d_]+)\s*$", sentence[:match.start()])
    if not before or match.group(2):
        return False
    phrase = r"\b" + re.escape(before.group(1)) + r"\s*" + re.escape(match.group(1)) + r"(?![\w.,%])"
    return any(re.search(phrase, name, re.I) for name in names)


def parse_claims(lines, cells=None):
    """Every digit number in the running text, with its sentence, so none can be skipped."""
    lines = unfenced(lines)
    names = {c[k] for c in (cells or {}).values() for k in ("row_label", "column")}
    claims, spelled, as_names, unread = {}, [], [], []
    previous = ""
    for number, line in enumerate(lines, 1):
        before, previous = previous, line.strip()
        if line.lstrip().startswith("|"):
            continue
        if line.lstrip().startswith("#"):
            if re.search(r"\d", line):
                unread.append({"line": number, "sentence": line.strip()})
            continue
        # "1. " is a list marker only at the start of a block or after another list item
        if not before or LIST_MARKER_RE.match(before) or before.startswith("#"):
            line = LIST_MARKER_RE.sub("", line)
        joined = bool(before) and not before.startswith(("#", "|")) and not re.search(r"[.!?:]$", before)
        for sentence in sentences(line):
            if WORD_NUMBERS.search(sentence):
                spelled.append({"line": number, "sentence": sentence.strip()})
            covered = []
            for m in NUMBER_RE.finditer(sentence):
                if len(m.group(1)) > 18:
                    continue
                covered.append(m.span(1))
                if part_of_a_name(sentence, m, names):
                    as_names.append({"line": number, "written": m.group(0).strip(), "sentence": sentence.strip()})
                    continue
                claim_id = f"N{len(claims) + 1}"
                claims[claim_id] = {"line": number, "sentence": sentence.strip(), "written": m.group(0).strip(),
                                    "value": to_decimal(m.group(1)), "percent": bool(m.group(2)),
                                    "whole_line": not joined and bool(re.search(r"[.!?]$", sentence.strip()))}
            if any(not any(a <= d.start() < b for a, b in covered) for d in re.finditer(r"\d+", sentence)):
                unread.append({"line": number, "sentence": sentence.strip()})
    return claims, spelled, as_names, unread


def words(text):
    found = set()
    for w in re.findall(r"[^\W\d_]+", text.lower()):
        if len(w) > 2 and w not in STOPWORDS:
            found.add(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return found


def named_rows(sentence, cells, table):
    """Rows of this table whose own words (not shared with other rows) appear in the sentence."""
    labels = {c["row"]: words(c["row_label"]) for c in cells.values() if c["table"] == table}
    said = words(sentence)
    named = set()
    for row, own in labels.items():
        others = set().union(*[v for r, v in labels.items() if r != row]) if len(labels) > 1 else set()
        if said & (own - others):
            named.add(row)
    return named


def compute(operation, values):
    if operation == "same":
        return values[0]
    a, b = values
    if operation == "difference":
        return abs(a - b)
    if b == 0:
        return None
    if operation == "percent_of":
        return a / b * 100
    return abs(a - b) / abs(b) * 100


def rounded_like(value, claimed):
    places = Decimal(1).scaleb(min(0, claimed.as_tuple().exponent))
    return value.quantize(places, rounding=ROUND_HALF_UP)


def exact(text):
    """Words and numbers in order, unchanged. No plural trimming: "Aid" is not "AIDS"."""
    return re.findall(r"\d+(?:[.,]\d+)*|[^\W\d_]+", text.lower())


def take(have, wanted):
    """Remove one exact, unbroken, in-order run of words. None if it is not there."""
    size = len(wanted)
    for i in range(len(have) - size + 1):
        if size and have[i:i + size] == wanted:
            return have[:i] + ["|"] + have[i + size:]
    return None


def same_name_key(name):
    return tuple(w for w in exact(name) if w not in FILLER)


def link_doubts(claim, operation, picked, cells, claims):
    """A firm verdict only for a sentence made of the exact row and column names, the number and filler words."""
    cell, doubts = picked[0], []
    if not claim["whole_line"]:
        doubts.append("the sentence is wrapped over lines or has no full stop")
    if not PLAIN_CELL.match(cell["text"]):
        doubts.append("the table cell is not one plain number")
    wanted = same_name_key(cell["row_label"])
    if len({(c["table"], c["row"]) for c in cells.values() if same_name_key(c["row_label"]) == wanted}) > 1:
        doubts.append("more than one table row has this name or one very like it")
    column_key = same_name_key(cell["column"])
    if len({c["col"] for c in cells.values()
            if c["table"] == cell["table"] and same_name_key(c["column"]) == column_key}) > 1:
        doubts.append("more than one column has this name or one very like it")
    before, _, after = claim["sentence"].partition(claim["written"])
    unit = re.search(r"\(([^()]*)\)\s*$", cell["column"])
    column = cell["column"][:unit.start()] if unit else cell["column"]
    # Only letters, digits, spaces, commas and one final full stop, plus signs the names themselves use
    allowed = set(" ,") | set(cell["row_label"]) | set(cell["column"])
    rest = before + " " + after.rstrip()
    rest = rest[:-1] if rest.endswith(".") else rest
    odd = sorted({ch for ch in rest if not ch.isalnum() and ch not in allowed})
    if odd:
        doubts.append("the sentence has a sign code does not understand: " + " ".join(odd[:4]))
    behind = exact(after)
    if unit:
        words_of_unit = exact(unit.group(1))
        if words_of_unit and behind[:len(words_of_unit)] == words_of_unit:
            behind = behind[len(words_of_unit):]
        elif words_of_unit:
            doubts.append("the unit does not come right after the number")
    left = exact(before) + ["|"] + behind
    for label, name in (("column", column), ("row", cell["row_label"])):
        remaining = take(left, exact(name))
        if remaining is None:
            doubts.append(f"the {label} name is not written exactly and in order")
        else:
            left = remaining
    extra = [w for w in left if w != "|" and w not in FILLER]
    if extra:
        doubts.append("the sentence has words the table row and column do not: " + ", ".join(extra[:6]))
    if claim["percent"] != cell["percent"]:
        doubts.append("one is a percentage and the other is not")
    return doubts


def judge(claim, operation, ids, cells, claims):
    """Return (verdict, computed or None, reasons)."""
    if operation == "not_from_a_table":
        return "NOT LINKED", None, ["the model found no table cell for this number"]
    if operation not in OPERATIONS or len(ids) != OPERATIONS[operation] or any(i not in cells for i in ids) \
            or len(set(ids)) != len(ids):
        return "BAD LINK", None, ["operation or cell ids are not valid"]
    picked = [cells[i] for i in ids]
    computed = compute(operation, [c["value"] for c in picked])
    if computed is None:
        return "CHECK BY HAND", None, ["cannot divide by zero"]
    try:
        shown = rounded_like(computed, claim["value"])
    except ArithmeticError:
        return "CHECK BY HAND", None, ["the numbers are too large to compare"]
    fits = shown == claim["value"]
    if operation == "same":
        shown, fits = computed, computed == claim["value"]  # no rounding for a direct comparison
        doubts = link_doubts(claim, operation, picked, cells, claims)
        if doubts:
            return "CHECK BY HAND", shown, [("the numbers agree" if fits else "the numbers differ")] + doubts
    if operation != "same":
        return "CHECK BY HAND", shown, [("the arithmetic agrees" if fits else "the arithmetic differs"),
                                        "check that this is the calculation the sentence means"]
    if fits:
        return "SAME AS THE CELL", shown, ["the number equals the linked cell"]
    return "DIFFERENT FROM THE CELL", shown, ["the number is not the one in the linked cell"]
