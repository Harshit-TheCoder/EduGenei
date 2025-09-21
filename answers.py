# split_and_format_answers_minimal.py
import re
import fitz  # PyMuPDF
import os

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
    t = raw
    # 1) Join patterns like "71)\nA" -> "71) A"
    t = re.sub(r'(\d{1,3}\s*[\.\)])\s*\n\s*([\(\[]?[A-Za-z0-9TF][\)\]]?)', r'\1 \2', t)
    # 2) Join "71.\n(A" -> "71. (A"
    t = re.sub(r'(\d{1,3}\s*[\.\)])\s*\n\s*\(', r'\1 (', t)
    # 3) Attach an isolated short token before next question number
    t = re.sub(r'\n\s*([A-Za-z0-9TF\-\.,])\s*\n(?=\s*\d{1,3}\s*[\.\)])', r' \1\n', t)
    # 4) Collapse triple newlines and trim line ends
    t = re.sub(r'\n{3,}', '\n\n', t)
    t = "\n".join([ln.strip() for ln in t.splitlines()])
    return t

def split_into_units(all_text):
    parts = re.split(r'(Unit\s*\d+)', all_text, flags=re.IGNORECASE)
    if len(parts) <= 1:
        return [("All", all_text.strip())]
    units = []
    for i in range(1, len(parts), 2):
        label = parts[i].strip()
        content = parts[i+1].strip() if i+1 < len(parts) else ""
        normalized_label = re.sub(r'\s+', '', label, flags=re.IGNORECASE)  # Unit1 style
        units.append((normalized_label, content))
    return units

def parse_answers_block(block_text):
    t = block_text
    single_line = re.sub(r'\n+', ' ', t)
    ans = {}
    for m in re.finditer(r'(\d{1,3})\s*[\.\)]\s*\(?\s*([A-Za-z0-9TF\-\.,×××/:\s\(\)×₹Rs\$\u20B9]+?)\s*\)?(?=\s*\d{1,3}\s*[\.\)]|$)', single_line):
        q = int(m.group(1))
        a = m.group(2).strip()
        ans[q] = a
    if not ans:
        for line in block_text.splitlines():
            m = re.match(r'\s*(\d{1,3})\s*[\.\)]\s*\(?\s*([A-Za-z0-9TF\-\.,×/:\s\(\)×₹Rs\$\u20B9]+?)\s*\)?\s*$', line)
            if m:
                q = int(m.group(1)); a = m.group(2).strip()
                ans[q] = a
    return ans

def split_answer_into_values(ans_raw):
    if not ans_raw:
        return []
    s = ans_raw.strip()
    if re.search(r'\(?[aA]\)|\([a-d]\)', s):
        parts = re.split(r'(\([a-dA-D]\))', s)
        vals = []
        i = 0
        while i < len(parts):
            if re.match(r'\([a-dA-D]\)', parts[i]):
                label = parts[i]
                text = parts[i+1].strip() if i+1 < len(parts) else ""
                vals.append(f"{label}{text}".strip())
                i += 2
            else:
                if parts[i].strip():
                    rest = parts[i].strip()
                    for p in re.split(r'\s*[;,]\s*', rest):
                        if p.strip():
                            vals.append(p.strip())
                i += 1
        return [v for v in vals if v]
    if ';' in s:
        parts = [p.strip() for p in s.split(';') if p.strip()]
        return parts
    if ',' in s:
        parts = [p.strip() for p in s.split(',') if p.strip()]
        return parts
    if '/' in s:
        parts = [p.strip() for p in s.split('/') if p.strip()]
        return parts
    if re.search(r'\band\b', s, flags=re.I):
        parts = [p.strip() for p in re.split(r'\band\b', s, flags=re.I) if p.strip()]
        return parts
    return [s]

def format_unit_answers(unit_label, parsed):
    lines = []
    for q in sorted(parsed.keys()):
        raw = parsed[q]
        values = split_answer_into_values(raw)
        joined = ", ".join(values) if values else raw
        lines.append(f"{q}) {joined}")
    return lines

def main():
    raw = extract_text_with_pymupdf(ANSWER_PDF)
    normalized = normalize_answers_text(raw)
    units = split_into_units(normalized)
    if not units:
        units = [("All", normalized)]

    for unit_label, content in units:
        parsed = parse_answers_block(content)
        formatted_lines = format_unit_answers(unit_label, parsed)
        out_formatted = os.path.join(OUTPUT_DIR, f"{unit_label}_formatted_answers.txt")
        with open(out_formatted, "w", encoding="utf-8") as f:
            f.write("\n".join(formatted_lines))
        # print(f"Saved formatted answers: {out_formatted}  (entries: {len(parsed)})")

if __name__ == "__main__":
    main()
