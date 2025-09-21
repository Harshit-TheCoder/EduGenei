# split_and_parse_answers.py
import re
import fitz  # PyMuPDF
import os
import json

ANSWER_PDF = "documents/feep1an.pdf"
OUTPUT_DIR = "documents/answers_split"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def extract_text_with_pymupdf(pdf_path):
    doc = fitz.open(pdf_path)
    pages = []
    for p in doc:
        pages.append(p.get_text("text"))
    return "\n".join(pages)

def normalize_answers_text(raw):
    """
    Normalize problematic newlines and spacing so that patterns like:
      '71)\nA' , '71.\n(A)', '72)\n  (B)'  become '71) A' or '71. (A)'
    Also remove weird repeated page headers that look like short numeric lines.
    """
    t = raw

    # 1) If a digit+punctuation (e.g. "71)" or "71.") is followed by newline then a short token,
    #    join them on same line: "71)\nA" -> "71) A"
    t = re.sub(r'(\d{1,3}\s*[\.\)])\s*\n\s*([\(\[]?[A-Za-z0-9TF][\)\]]?)', r'\1 \2', t)

    # 2) Also join cases where there is a newline between number and an open parenthesis: "71.\n(A"
    t = re.sub(r'(\d{1,3}\s*[\.\)])\s*\n\s*\(', r'\1 (', t)

    # 3) Occasionally the answer letter sits alone on a line without parentheses, try to attach it:
    #    e.g.  "71.\nA\n72." -> handled by (1) but this extra pass helps
    t = re.sub(r'\n\s*([A-Za-z0-9TF\-\.,])\s*\n(?=\s*\d{1,3}\s*[\.\)])', r' \1\n', t)

    # 4) Replace multiple newlines & whitespace with single newline where appropriate
    #    but keep single newlines that separate answer runs.
    t = re.sub(r'\n{3,}', '\n\n', t)
    # 5) Clean trailing/leading spaces on each line
    t = "\n".join([ln.strip() for ln in t.splitlines()])

    return t

def split_into_units(all_text):
    """
    Split by "Unit 1", "Unit 2", ... (case-insensitive).
    Returns list of tuples: [(unit_label, content), ...]
    If no unit markers found, returns [("All", all_text)]
    """
    parts = re.split(r'(Unit\s*\d+)', all_text, flags=re.IGNORECASE)
    if len(parts) <= 1:
        return [("All", all_text.strip())]

    units = []
    # parts like ["header", "Unit 1", "content1", "Unit 2", "content2", ...]
    for i in range(1, len(parts), 2):
        label = parts[i].strip()       # e.g. "Unit 1" or "UNIT 2"
        content = parts[i+1].strip() if i+1 < len(parts) else ""
        # normalize label to UnitN (no spaces)
        normalized_label = re.sub(r'\s+', '', label, flags=re.IGNORECASE)
        units.append((normalized_label, content))
    return units

def parse_answers_block(block_text):
    """
    Given a cleaned block of answers (e.g. for a single unit), parse into dict {int: token}.
    Handles formats like:
      '1. (C) 2. (B) 3. (D) ...'
      '1. A 2. B 3. C ...'
      lines '1. (C)\n2. (B)\n...'
    """
    t = block_text

    # Make it easier by converting newlines to spaces for inline patterns, but keep single-line entries too.
    single_line = re.sub(r'\n+', ' ', t)

    ans = {}
    # Pattern: number, dot or ), optional spaces, optional '(', token, optional ')'
    # Use a lookahead for next number or EOL
    for m in re.finditer(r'(\d{1,3})\s*[\.\)]\s*\(?\s*([A-Za-z0-9TF\-\.,]+?)\s*\)?(?=\s*\d{1,3}\s*[\.\)]|$)', single_line):
        q = int(m.group(1))
        a = m.group(2).strip()
        ans[q] = a

    # Fallback: try line-based parsing if above didn't find anything
    if not ans:
        for line in block_text.splitlines():
            m = re.match(r'\s*(\d{1,3})\s*[\.\)]\s*\(?\s*([A-Za-z0-9TF\-\.,]+?)\s*\)?\s*$', line)
            if m:
                q = int(m.group(1)); a = m.group(2).strip()
                ans[q] = a

    return ans

def main():
    raw = extract_text_with_pymupdf(ANSWER_PDF)
    normalized = normalize_answers_text(raw)

    units = split_into_units(normalized)
    if not units:
        print("No unit markers found; writing whole file as 'All.txt'.")
        units = [("All", normalized)]

    for unit_label, content in units:
        out_txt = os.path.join(OUTPUT_DIR, f"{unit_label}.txt")
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(content)
        parsed = parse_answers_block(content)
        out_json = os.path.join(OUTPUT_DIR, f"{unit_label}_parsed.json")
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(parsed, f, indent=2, ensure_ascii=False)
        print(f"Saved: {out_txt}  (+ parsed mapping {out_json}, {len(parsed)} entries)")

if __name__ == "__main__":
    main()
