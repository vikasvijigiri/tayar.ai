"""Convert the reviewed legacy SQL question seed into Firestore JSON.

This is a one-way data-export utility; it does not connect to Supabase.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def split_fields(text: str) -> list[str]:
    fields, start, depth = [], 0, 0
    quoted = False
    i = 0
    while i < len(text):
        char = text[i]
        if char == "'":
            if quoted and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            quoted = not quoted
        elif not quoted:
            if char == "(": depth += 1
            elif char == ")": depth -= 1
            elif char == "," and depth == 0:
                fields.append(text[start:i].strip())
                start = i + 1
        i += 1
    fields.append(text[start:].strip())
    return fields


def tuples_from_values(text: str) -> list[str]:
    tuples, start, depth = [], None, 0
    quoted = False
    i = 0
    while i < len(text):
        char = text[i]
        if char == "'":
            if quoted and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            quoted = not quoted
        elif not quoted:
            if char == "(":
                if depth == 0:
                    start = i + 1
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0 and start is not None:
                    tuples.append(text[start:i])
                    start = None
        i += 1
    return tuples


def statement_end(text: str, start: int) -> int:
    quoted = False
    i = start
    while i < len(text):
        if text[i] == "'":
            if quoted and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            quoted = not quoted
        elif text[i] == ";" and not quoted:
            return i
        i += 1
    return len(text)


def sql_string(value: str) -> str:
    match = re.fullmatch(r"'(.*)'", value.strip(), re.S)
    if not match:
        raise ValueError(f"Expected SQL string: {value[:80]}")
    return match.group(1).replace("''", "'")


def rows_from_file(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    marker = "insert into public.questions"
    start = 0
    output = []
    while True:
        insert = text.find(marker, start)
        if insert < 0:
            break
        values = text.find("values", insert)
        end = statement_end(text, values)
        if values < 0 or end < 0:
            break
        block = text[values + len("values"):end]
        for tuple_text in tuples_from_values(block):
            fields = split_fields(tuple_text)
            if len(fields) != 13 or not fields[0].strip().startswith("'"):
                continue
            topic = re.search(r"slug\s*=\s*'([^']+)'", fields[2])
            options = json.loads(sql_string(fields[4].removesuffix("::jsonb")))
            steps = json.loads(sql_string(fields[6].removesuffix("::jsonb")))
            record = {
                "id": sql_string(fields[0]), "exam_id": sql_string(fields[1]),
                "topic_id": topic.group(1) if topic else None,
                "question_text": sql_string(fields[3]), "options": options,
                "answer_key": sql_string(fields[5]), "solution_steps": steps,
                "source_document": sql_string(fields[7]), "source_page": sql_string(fields[8]),
                "source_verified": fields[9].lower() == "true", "difficulty": int(fields[10]),
                "syllabus_weight": float(fields[11]), "active": fields[12].lower() == "true",
            }
            output.append(record)
        start = end + 1
    return output


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    files = sorted((root / "supabase").glob("seed_verified_math*.sql"))
    records = []
    seen = set()
    for path in files:
        for record in rows_from_file(path):
            if record["id"] not in seen:
                seen.add(record["id"])
                records.append(record)
    output = root / "firestore" / "questions.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Converted {len(records)} verified questions to {output}")


if __name__ == "__main__":
    main()
