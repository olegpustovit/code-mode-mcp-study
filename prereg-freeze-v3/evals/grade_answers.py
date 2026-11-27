"""Parsers for the standard task answer and Markdown formats."""
from collections import Counter
from decimal import Decimal
import json
import re

NUMBER = r"\d+(?:\.\d+)?"
EURO = rf"(?:€\s*{NUMBER}|EUR\s+{NUMBER}|{NUMBER}\s*(?:EUR|euros?))"
FOREIGN = r"\b(?:USD|GBP|CAD|AUD|JPY|CHF|dollars?|pounds?|cents?)\b|[$£¥]"


def clean(text):
    return re.sub(r"https?://[^\s)]+", "", text.replace("**", "").replace("`", "")).strip()


def lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def amount(text):
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text.strip())
    if not re.fullmatch(rf"(?:{NUMBER}|{EURO})\.?", text, re.I):
        return None
    return Decimal(re.search(NUMBER, text)[0])


def money_answer(text, expected, *, operands=None, components=()):
    text = clean(text)
    if re.search(FOREIGN + r"|\bor\s+(?:€\s*)?\d", text, re.I):
        return False
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    expected = Decimal(str(expected))
    answer_lines = lines(text)
    explicit = {amount(match[0]) for match in re.finditer(EURO, text, re.I)}
    stated = [value for line in answer_lines if (value := amount(line)) is not None]
    if operands:
        left, right = operands
        equation = re.fullmatch(rf"({NUMBER})\s*[-−–]\s*({NUMBER})\s*=\s*(.+)", text)
        if equation:
            return (Decimal(equation[1]), Decimal(equation[2]), amount(equation[3])) == (left, right, expected)
        # Supporting currency operands are valid with a separately stated result.
        if stated == [expected]:
            support = set()
            for line in answer_lines:
                for label, operand in (("budget", left), ("rent", right)):
                    if re.search(rf"\b{label}\b", line, re.I):
                        support.update(amount(m[0]) for m in re.finditer(EURO, line, re.I)
                                       if amount(m[0]) == operand)
            return explicit <= {expected} | support
    if stated and set(stated) != {expected}:
        return False
    if not stated and explicit != {expected}:
        return False
    for line in answer_lines:
        # Currency-free breakdown values are decimal amounts. Dates and counts can remain prose.
        decimals = {Decimal(value) for value in re.findall(r"\b\d+\.\d+\b", line)}
        if decimals - {expected, *components}:
            return False
    return explicit <= {expected, *components}


def code_only(text, code):
    text = clean(text)
    return ({value.upper() for value in re.findall(r"\b[A-Z]{2,}-\d+\b", text, re.I)} == {code}
            and not re.search(rf"\b(?:not|isn't)\s+{re.escape(code)}\b", text, re.I))


def unique_object(items):
    if len(dict(items)) != len(items):
        raise ValueError("duplicate mapping key")
    return dict(items)


def monthly_json(text, truth):
    try:
        got = json.loads(clean(text).removeprefix("json\n"), object_pairs_hook=unique_object,
                         parse_float=Decimal)
    except ValueError:
        return False
    return isinstance(got, dict) and {k: amount(str(v)) for k, v in got.items()} == {
        k: Decimal(str(v)) for k, v in truth.items()
    }


def markdown_body(value):
    return value.get("markdown", "") if isinstance(value, dict) else value


def monthly_table(body, truth):
    rows = []
    eur = None
    in_table = False
    for line in lines(clean(body)):
        if "|" not in line:
            in_table = False
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if cells[0].lower() == "month":
            columns = [i for i, c in enumerate(cells) if re.search(r"\bEUR\b|€", c, re.I)]
            eur = columns[0] if len(columns) == 1 else None
            in_table = True
        elif in_table and re.fullmatch(r"[-: ]+", cells[0]):
            continue
        elif re.fullmatch(r"\d{4}-\d{2}", cells[0]):
            index = eur if eur is not None else 1
            if not in_table or index >= len(cells):
                return False
            raw = cells[index]
            if eur is None and not re.fullmatch(EURO, raw, re.I):
                return False
            rows.append((cells[0], amount(raw)))
        elif in_table and cells[0].lower() != "total":
            return False
    return Counter(rows) == Counter((k, Decimal(str(v))) for k, v in truth.items())


def backlog_titles(text, expected):
    found = []
    want = Counter(title.lower() for title in expected)
    bare = lines(clean(text).lower())
    plain = bool(bare and bare[0] in want)
    for line in bare:
        if line.startswith("|"):
            cells = [v.strip() for v in line.strip("|").split("|")]
            if cells[0] in {"identifier", "id", "title"} or re.fullmatch(r"[-:]+", cells[0]):
                continue
            found.append(cells[-1])
        else:
            item = re.sub(r"^(?:[-*]|\d+[.)])\s+|^evl-\d+:\s*", "", line)
            item = re.sub(r"^evl-\d+:\s*", "", item)
            if plain or item != line or item.startswith(("eval-seed:", "eval-bulk:")):
                found.append(item)
    return Counter(found) == want


def paired_statuses(text, expected, statuses):
    choices = "|".join(re.escape(s.lower()) for s in statuses)
    result = {title: [] for title in expected}
    for line in lines(clean(text).lower()):
        matching = [title for title in expected if title in line]
        values = re.findall(rf"\b(?:{choices})\b", line)
        if matching and values:
            if len(matching) != 1 or len(values) != 1 or re.search(r"\bnot\b", line):
                return False
            result[matching[0]].extend(values)
    return all(result[title] == [status.lower()] for title, status in expected.items())


def top_account(text, totals):
    rows = lines(clean(text).lower())
    winner = max(totals, key=totals.get)
    if not rows or not rows[0].startswith(winner + ":"):
        return False
    if amount(rows[0].removeprefix(winner + ":")) != Decimal(str(totals[winner])):
        return False
    if re.search(FOREIGN, " ".join(rows), re.I):
        return False
    for row in rows[1:]:
        for account, total in totals.items():
            if account not in row:
                continue
            if row.startswith("|"):
                claimed = amount(row.strip("|").split("|")[-1])
                if claimed != Decimal(str(total)):
                    return False
                continue
            for clause in re.split(r";|\band\b", row):
                if account not in clause:
                    continue
                values = {amount(m[0]) for m in re.finditer(EURO, clause, re.I)}
                if values and values != {Decimal(str(total))}:
                    return False
    return True
