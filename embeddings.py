# pair_questions_answers.py
import re
import fitz  # PyMuPDF

QUESTION_PDF = "documents/feep108.pdf"
ANSWER_TXT = "documents/answers_split/Unit8_formatted_answers.txt"  # your answers file

def extract_text_with_pymupdf(pdf_path):
    doc = fitz.open(pdf_path)
    return "\n".join(p.get_text("text") for p in doc)

def split_into_questions(raw_text):
    raw_text = raw_text.replace("\r", "\n")
    parts = re.split(r'\n(?=\s*\d{1,3}\s*[.)]\s+)', "\n" + raw_text)
    qdict = {}
    for part in parts:
        m = re.match(r'\s*(\d{1,3})\s*[.)]\s*(.*)', part, re.S)
        if m:
            qnum = int(m.group(1))
            qbody = m.group(2).strip()
            qdict[qnum] = qbody
    return qdict

def normalize_question_text(qtext):
    qtext = re.sub(r'\b\d{1,2}\.\d{1,2}\.\d{2,4}\b', ' ', qtext)
    qtext = re.sub(r'\n\s*\(?([A-D])\)?\s*\n\s*', r' (\1) ', qtext)
    qtext = re.sub(r'\)\s*\n\s*', ') ', qtext)
    qtext = re.sub(r'([A-Za-z0-9\)\]])\s*\n\s*([A-Za-z0-9\(\[])', r'\1 \2', qtext)
    qtext = re.sub(r'\s*\n\s*', ' ', qtext)
    return re.sub(r'[ \t]{2,}', ' ', qtext).strip()

def extract_options(qtext):
    opts = {}
    pat = re.compile(r'\(\s*([A-D])\s*\)\s*([^()]+?)(?=(\(\s*[A-D]\s*\))|$)', re.S)
    for m in pat.findall(qtext):
        opts[m[0]] = re.sub(r'\s+', ' ', m[1].strip())
    if opts:
        return opts
    pat2 = re.compile(r'([A-D])\)\s*([^A-D]+?)(?=(?:[A-D]\))|$)', re.S)
    for m in pat2.findall(qtext):
        opts[m[0]] = re.sub(r'\s+', ' ', m[1].strip())
    return opts

def parse_answers_from_txt(path):
    text = open(path, encoding="utf-8").read()
    ans = {}
    # parse lines like "1) A -> ..." or "1) A" or "1) (A)" or "1) 123"
    # Accept either "1) ..." or "1. ..." styles
    for m in re.finditer(r'(\d{1,3})\s*[.)]\s*(.+?)(?=(?:\n\s*\d{1,3}\s*[.)]\s*)|$)', text, re.S):
        q = int(m.group(1))
        a = m.group(2).strip()
        # if a contains "->", take left side as token (common if file formatted earlier)
        if '->' in a:
            token = a.split('->', 1)[0].strip()
        else:
            token = a
        # normalize token like "(B)" -> "B"
        token = token.strip()
        token = re.sub(r'^\(|\)$', '', token).strip()
        ans[q] = token
    # fallback: simple line parser if above didn't catch anything
    if not ans:
        for line in text.splitlines():
            m = re.match(r'\s*(\d{1,3})\s*[.)]\s*(.+)', line)
            if m:
                q = int(m.group(1)); a = m.group(2).strip()
                token = re.sub(r'^\(|\)$', '', a).strip()
                ans[q] = token
    return ans

def pair_and_write(question_pdf, answer_txt, out_file="paired_QA_chap8.txt"):
    q_raw = extract_text_with_pymupdf(question_pdf)
    questions = split_into_questions(q_raw)
    answers = parse_answers_from_txt(answer_txt)

    with open(out_file, "w", encoding="utf-8") as f:
        for qnum in sorted(questions.keys()):
            qtext = normalize_question_text(questions[qnum])
            opts = extract_options(qtext)
            token = answers.get(qnum)

            # Write question
            f.write(f"Q{qnum}) {qtext}\n")

            # Decide how to present answer
            if not token:
                f.write(f"A{qnum}) No Answer Found\n")
            else:
                # single letter like A/B/C/D/T/F ?
                m = re.match(r'^[A-DTF]$', token.strip(), re.I)
                if m:
                    letter = token.strip().upper()
                    if opts and letter in opts:
                        f.write(f"A{qnum}) {letter} -> {opts[letter]}\n")
                    else:
                        f.write(f"A{qnum}) {letter}\n")
                else:
                    # token might already include full answer like "(a) 12sq units" or numeric text
                    f.write(f"A{qnum}) {token}\n")

            f.write("\n" + "-"*60 + "\n\n")

    print(f"Saved paired QA file: {out_file}")

if __name__ == "__main__":
    pair_and_write(QUESTION_PDF, ANSWER_TXT)
