"""Parse uploaded lists without silently shifting question numbers."""
import csv
import io
import re
import zipfile
from pathlib import Path

from openpyxl import load_workbook


def sheet_rows(file, demo):
    try:
        with zipfile.ZipFile(file) as z:
            if sum(f.file_size for f in z.infolist()) > (2 if demo else 64)*1024*1024:
                raise ValueError("Please upload a smaller workbook or export the answer column as CSV.")
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid Excel file. Save it as .xlsx or CSV.") from exc
    try:
        file.seek(0)
        book = load_workbook(file, read_only=True, data_only=False, keep_links=False)
        try:
            first = book.worksheets[0]
            first.reset_dimensions()
            rows = []
            cells = 0
            for row in first.iter_rows(values_only=True):
                cells += len(row)
                if demo and (len(rows) > 2000 or cells > 20000):
                    raise ValueError("Workbook too large for the demo.")
                rows.append([str(v).strip() if v is not None else '' for v in row])
            return rows
        finally:
            book.close()
    except Exception as exc:
        raise ValueError("Cannot open this workbook. Try saving the first sheet as CSV.") from exc


def text_rows(file):
    try:
        raw = file.read()
        text = raw.decode("utf-16" if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else "utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("Use UTF-8 text, CSV or an Excel .xlsx file.") from exc
    lines = text.strip().splitlines()
    sep = next((s for s in ('\t', ',', ';') if any(s in line for line in lines)), None)
    if sep:
        try:
            return [[v.strip() for v in row] for row in csv.reader(lines, delimiter=sep, strict=True)]
        except csv.Error as exc:
            raise ValueError("Check the separators in the answer list.") from exc
    rows = []
    for line in lines:
        line = line.strip()
        pair = re.fullmatch(r'((?:q(?:uestion)?\s*)?\d+)\s*[:.)=\-]\s*(\S+)', line, re.I)
        rows.append(list(pair.groups()) if pair else line.split())
    return rows


def parse_answers(file, demo=False):
    ext = Path(file.filename).suffix.lower()
    if ext not in ('.xlsx', '.csv', '.txt'):
        raise ValueError("Choose an XLSX, CSV or TXT answer list.")
    rows = sheet_rows(file.stream, demo) if ext == '.xlsx' else text_rows(file.stream)
    for row in rows:
        while row and not row[-1]:
            row.pop()
    while rows and not rows[-1]:
        rows.pop()
    if not rows:
        raise ValueError("The answer list is empty.")
    heading = re.sub('[^a-z]', '', ''.join(rows[0]).lower())
    headers = ('answer', 'answers', 'answerkey', 'correctanswer', 'key', 'ans', 'option', 'correctoption')
    prefixes = ('q', 'qno', 'question', 'questionno', 'questionnumber', 'no', 'srno', 'qn', 'sno')
    numbered = any(heading == prefix + h for prefix in prefixes for h in headers)
    if numbered or heading in headers:
        rows.pop(0)
    if not rows:
        raise ValueError("Add the answers below the header.")
    number = re.compile(r'(?:q(?:uestion)?\s*)?(\d+)[.):]?', re.I)
    if len(rows[0]) == 2 and number.fullmatch(rows[0][0]):
        numbered = True
    answers = []
    for i, row in enumerate(rows, start=1):
        if not row or not all(row):
            raise ValueError(f"Missing answer near Q{len(answers)+1}. Fill empty cells or rows before uploading.")
        if numbered:
            match = number.fullmatch(row[0])
            if len(row)!=2 or not match or int(match[1])!=i:
                raise ValueError(f"Expected question {i} and its answer. Check for missing or duplicate numbers.")
            row = row[1:]
        elif len(rows)>1 and len(row)!=1:
            raise ValueError("Use one answer per row, or two columns labelled Question and Answer.")
        for value in row:
            if demo and len(answers) >= 2000:
                raise ValueError("Use up to 2000 questions in the public demo.")
            value = value.upper().strip()
            if not 1 <= len(value) <= 12 or value.startswith('=') or not value.isprintable():
                raise ValueError(f"Invalid answer for Q{len(answers)+1}. Use plain values of up to 12 characters.")
            answers.append(value)
    return answers
