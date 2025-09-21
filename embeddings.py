# fix_and_print_qa.py
import re
import fitz  # PyMuPDF

QUESTION_PDF = "documents/feep102.pdf"
ANSWER_PDF = "documents/feep1an.pdf"

def extract_text_with_pymupdf(pdf_path):
    doc = fitz.open(pdf_path)
    pages = []
    for p in doc:
        pages.append(p.get_text("text"))
    return "\n".join(pages)

def split_into_questions(raw_text):
    """
    Split by question numbers like:
    '\n1.' or '\n1)' or start of document '1.'
    Returns dict {qnum: raw_question_blob}
    """
    raw_text = raw_text.replace("\r", "\n")
    # Use lookahead to split at newlines followed by a number + '.' or ')'
    parts = re.split(r'\n(?=\s*\d{1,3}\s*[.)]\s+)', "\n" + raw_text)
    qdict = {}
    for part in parts:
        m = re.match(r'\s*(\d{1,3})\s*[.)]\s*(.*)', part, re.S)
        if m:
            qnum = int(m.group(1))
            qbody = m.group(2).strip()
            qdict.setdefault(qnum, []).append(qbody)  # collect duplicates if any
    # convert lists to single string (join duplicates with newline if multiple)
    qdict = {k: "\n".join(v) for k, v in qdict.items()}
    return qdict

def normalize_question_text(qtext):
    """
    Clean up internal newlines that break option formatting, headers/footers noise.
    Strategy:
      - Remove page headers/footers if they look like dates (simple heuristics)
      - Collapse short-line breaks that split options or numeric fragments
      - Replace multiple spaces with a single space
    """
    # remove obvious date-like tokens (simple heuristic)
    qtext = re.sub(r'\b\d{1,2}\.\d{1,2}\.\d{2,4}\b', ' ', qtext)  # dates like 11.4.2018
    # collapse sequences of linebreaks and spaces into a single space
    # but first, protect option labels like "(A)", "A)" by bringing them inline
    # Convert patterns where option letter sits alone on a line:
    # e.g. "\n(B)\n40000" -> " (B) 40000"
    qtext = re.sub(r'\n\s*\(?([A-D])\)?\s*\n\s*', r' (\1) ', qtext)
    # Also convert ")\n" (closing option marker followed by newline) to ') ' if followed by non-new-question-token
    qtext = re.sub(r'\)\s*\n\s*', ') ', qtext)
    # If a line ends with a single digit or short fragment and next line is digits/text, join
    qtext = re.sub(r'([A-Za-z0-9\)\]])\s*\n\s*([A-Za-z0-9\(\[])', r'\1 \2', qtext)
    # finally collapse any remaining newlines to spaces
    qtext = re.sub(r'\s*\n\s*', ' ', qtext)
    # normalize whitespace
    qtext = re.sub(r'[ \t]{2,}', ' ', qtext).strip()
    return qtext

def extract_options(qtext):
    """
    Return dict like {'A': '...', 'B': '...'} if options are present;
    tries several patterns.
    """
    opts = {}
    # Primary pattern: (A) text (B) text (C) text (D) text
    pattern = re.compile(r'\(\s*([A-D])\s*\)\s*([^()]+?)(?=(\(\s*[A-D]\s*\))|$)', re.S)
    matches = pattern.findall(qtext)
    if matches:
        for m in matches:
            letter = m[0]
            text = m[1].strip()
            opts[letter] = re.sub(r'\s+', ' ', text)
        return opts

    # Alternate pattern: A) text B) text etc.
    pattern2 = re.compile(r'([A-D])\)\s*([^A-D]+?)(?=(?:[A-D]\))|$)', re.S)
    matches2 = pattern2.findall(qtext)
    if matches2:
        for m in matches2:
            letter = m[0]
            text = m[1].strip()
            opts[letter] = re.sub(r'\s+', ' ', text)
        return opts

    return {}  # no options found

def parse_answers_from_master(raw_answer_text):
    # compact into single line and capture patterns like '1. (C) 2. (B) ...'
    t = raw_answer_text.replace("\n", " ")
    ans = {}
    for m in re.finditer(r'(\d{1,3})\s*\.\s*\(?([A-Za-z0-9TF\-\., ]+?)\)?(?=\s*\d{1,3}\s*\.)', t):
        q = int(m.group(1))
        a = m.group(2).strip()
        ans[q] = a
    # fallback: line-based
    if not ans:
        for line in raw_answer_text.splitlines():
            m = re.match(r'\s*(\d{1,3})\s*\.\s*(.*)', line)
            if m:
                ans[int(m.group(1))] = m.group(2).strip()
    return ans

def build_and_print_preview():
    q_raw = extract_text_with_pymupdf(QUESTION_PDF)
    a_raw = extract_text_with_pymupdf(ANSWER_PDF)

    questions = split_into_questions(q_raw)       # {num: raw_blob}
    answers = parse_answers_from_master(a_raw)    # {num: answer_token}

    # Clean & extract options
    cleaned = {}
    for qnum, blob in questions.items():
        clean = normalize_question_text(blob)
        options = extract_options(clean)
        cleaned[qnum] = {
            "raw": blob,
            "clean": clean,
            "options": options,
            "answer_token": answers.get(qnum)
        }

    # Report counts and missing numbers
    q_nums = sorted(cleaned.keys())
    a_nums = sorted(answers.keys())
    with open("formatted_QA_chap2.txt", "w", encoding="utf-8") as f:

        f.write(f"Questions extracted: {len(q_nums)}\n")
        f.write(f"Answers parsed:      {len(a_nums)}\n\n")
        f.write("--- Cleaned Q/A Preview ---\n\n")

        limit = 100
        for qnum in q_nums[:limit]:
            item = cleaned[qnum]
            # Build formatted string
            out = [f"Q{qnum}: {item['clean']}"]
            if item['options']:
                for letter in sorted(item['options'].keys()):
                    out.append(f"   {letter}) {item['options'][letter]}")
            else:
                out.append("   (no A/B/C/D options detected)")
            out.append(f"A{qnum}: {item['answer_token'] if item['answer_token'] else 'No Answer Found'}")
            out.append("-" * 70)

            # Join block and write + print
            block = "\n".join(out) + "\n"
            print(block)
            f.write(block + "\n")

if __name__ == "__main__":
    build_and_print_preview()
