"""Word version of the paper: work/tex/main.docx, made from main.tex with pandoc (math stays editable).
usage: python3 paper/emse/make_docx.py      needs work/tools/pandoc, work/tools/tectonic, pdftoppm and work/tools/csl/springer.csl"""
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

R = Path(__file__).resolve().parents[2]
W = R / "work" / "tex" / "docx"
W.mkdir(parents=True, exist_ok=True)
PANDOC = R / "work" / "tools" / "pandoc"
t = (R / "paper/emse/main.tex").read_text()
t = re.sub(r"(?<!\\)%.*", "", t)


def group(s, i):
    """text of the {group} that opens at s[i], and the index after it"""
    d, j = 0, i
    while True:
        if s[j] in "{}" and s[j - 1] != "\\":
            d += 1 if s[j] == "{" else -1
            if d == 0:
                return s[i + 1:j], j + 1
        j += 1


def number(label):
    return re.sub(r"^\w+:", "", label).replace("-", ".") if not label.startswith("fig") else "1"


title = group(t, t.index("]{", t.index(r"\title[")) + 1)[0]
abstract = group(t, t.index(r"\abstract{") + 9)[0]
keywords = group(t, t.index(r"\keywords{") + 9)[0]
mails = re.findall(r"\\email\{([^}]*)\}", t)
b = t[t.index(r"\maketitle") + 10:t.index(r"\bibliography{")]

# figure: compile the TikZ picture alone
tikz = re.search(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", b, re.S)[0]
solo = re.sub(r"\\ref\{([^}]*)\}", lambda m: number(m[1]), tikz)
(W / "fig1.tex").write_text("\\documentclass[border=3pt]{standalone}\n\\usepackage{amsmath,tikz}\\usetikzlibrary{arrows.meta}\n\\begin{document}\n"
                            + solo + "\n\\end{document}\n")
subprocess.run([R / "work/tools/tectonic", "--outdir", W, W / "fig1.tex"], check=True, capture_output=True)
subprocess.run(["pdftoppm", "-r", "400", "-png", "-singlefile", W / "fig1.pdf", W / "fig1"], check=True)
b = b.replace(tikz, r"\includegraphics[width=0.95\textwidth]{fig1.png}")

# numbers instead of automatic references
b = re.sub(r"\\begin\{equation\}\s*(.*?)\\label\{eq:(\d)\}\s*\\end\{equation\}", r"\\[\1\\]\n\nEQNUM\2\n", b, flags=re.S)
for q in ("B", r"S \cap T_e", "S", "T_e"):
    b = b.replace(f"|{q}|", rf"\left| {q} \right|")
b = b.replace(r"\mathrm{cov}", r"\text{cov}").replace(r"\mathrm{CC}", r"\text{CC}")
b = re.sub(r"\\(section|subsection)\{(.*)\}\\label\{([^}]*)\}", lambda m: rf"\{m[1]}{{{number(m[3])}~~{m[2]}}}", b)
b = re.sub(r"\\caption\{(.*)\}\\label\{([^}]*)\}",
           lambda m: rf"\caption{{\textbf{{{'Fig.' if m[2][0] == 'f' else 'Table'} {number(m[2])}.}} {m[1]}}}", b)
b = re.sub(r"\\ref\{([^}]*)\}", lambda m: number(m[1]), b)


# tables: drop layout commands, put notes below the table
def table(m):
    s = re.sub(r"\\setlength\{\\tabcolsep\}\{[^}]*\}|\\(footnotesize|scriptsize|centering)\b", "", m[0])
    s = re.sub(r"\\cmidrule(\(\w+\))?\{[^}]*\}", "", s).replace(r"\botrule", r"\bottomrule")
    s = re.sub(r">\{\\raggedright\\arraybackslash\}", "", s)
    n = re.search(r"\\par\\smallskip\\raggedright (.*)\n", s)
    return s.replace(n[0], "") + "\n\n" + n[1] + "\n" if n else s


def plain(s):
    """simple math as text, so that it follows the size of the surrounding text"""
    s = s.replace(r"$^{\dagger}$", r"\textsuperscript{†}").replace("$^{-}$", r"\textsuperscript{−}").replace("$<$", "<").replace("$>$", ">").replace("$-$", "−").replace(r"\checkmark", "✓")
    s = re.sub(r"\$p_\{\\mathrm\{Holm\}\}((?: *(?:\\le|<|=) *[\d.]+)?)\$",
               lambda m: r"\emph{p}\textsubscript{Holm}" + m[1].replace(r"\le", "≤"), s)
    s = re.sub(r"\$(p|\\lambda) *(=|\\le) *([\d.]+)\$", lambda m: f"\\emph{{{m[1].replace(chr(92) + 'lambda', 'λ')}}} {m[2].replace(chr(92) + 'le', '≤')} {m[3]}", s)
    s = s.replace("posterior $\\pi$ &", r"posterior \emph{π} &").replace("& $p(t)$ &", r"& \emph{p}(\emph{t}) &").replace("$1-p(t)$, DStar", r"1 − \emph{p}(\emph{t}), DStar")
    return re.sub(r"\$([et])_(\d)\$", r"\\emph{\1}\\textsubscript{\2}", s)


b = plain(b)
T = {}


def lift(m):
    n = re.search(r"Table (\d+)\.", m[0])[1]
    T[n] = table(m)
    return ""


b = re.sub(r"\\begin\{table\}.*?\\end\{table\}", lift, b, flags=re.S)
P = re.split(r"\n\s*\n", b)
for n in sorted(T, key=int):                                   # each table follows the paragraph that mentions it first
    start = next(i for i, q in enumerate(P) if q.startswith("\\section{5~~")) if int(n) > 3 else 0      # result tables are announced in Section 4
    i = next(i for i, q in enumerate(P) if i >= start and not q.startswith("\\begin{table}") and re.search(rf"(?:Tables?|and)~{n}\b", q))
    while i + 1 < len(P) and P[i + 1].startswith(("\\begin{table}", "\\[", "EQNUM")):
        i += 1
    P.insert(i + 1, T[n])
b = "\n\n".join(P)
while (i := b.find(r"\smallskip\noindent\fbox{\parbox{")) >= 0:
    _, j = group(b, i + len(r"\smallskip\noindent\fbox{\parbox"))
    text, j = group(b, j)
    b = b[:i] + "\\begin{quote}\n" + text + "\n\\end{quote}" + b[j + 1:].removeprefix(r"\smallskip")
b = b.replace(r"\backmatter", "")
head = "\\documentclass{article}\n\\usepackage{amsmath,amssymb,graphicx,booktabs}\n\\begin{document}\n"
front = (f"Corresponding author: Meysam Khazaei, {mails[0]}. Contributing author: {mails[1]}\n\n\\textbf{{Abstract}}\n\n"
         + re.sub(r"\s*\n\\textbf", r"\n\n\\textbf", abstract) + f"\n\n\\textbf{{Keywords:}} {keywords}\n\n")
(W / "paper.tex").write_text(head + front + b + "\n\\section*{References}\n\\end{document}\n")
(W / "meta.yaml").write_text(f'---\ntitle: "{title}"\nauthor:\n- "Meysam Khazaei and Saeed Parsa"\n'
                             "- School of Computer Engineering, Iran University of Science and Technology, Tehran, Iran\nlang: en-GB\n---\n")

# style template
ref = W / "reference.docx"
ref.write_bytes(subprocess.run([PANDOC, "--print-default-data-file", "reference.docx"], check=True, capture_output=True).stdout)
with zipfile.ZipFile(ref) as z:
    F = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
s = F["word/styles.xml"].decode()
s = re.sub(r"<w:rFonts [^>]*/>", '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Times New Roman"/>', s)
s = re.sub(r'<w:color w:val="(?!auto)[0-9A-Fa-f]{6}"[^>]*/>', '<w:color w:val="000000"/>', s)


def style(sid, ppr="", rpr=""):
    global s
    m = re.search(rf'<w:style [^>]*w:styleId="{sid}".*?</w:style>', s, re.S)
    if not m:
        raise SystemExit("no style " + sid)
    x = re.sub(r"<w:pPr>.*?</w:pPr>|<w:pPr ?/>|<w:rPr>.*?</w:rPr>|<w:rPr ?/>", "", m[0], flags=re.S)
    x = x.replace("</w:style>", (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + f'<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>{rpr}</w:rPr></w:style>')
    s = s.replace(m[0], x)


sp = lambda a, c, line=264: f'<w:spacing w:before="{a}" w:after="{c}" w:line="{line}" w:lineRule="auto"/>'
sz = lambda n: f'<w:sz w:val="{n}"/><w:szCs w:val="{n}"/>'
style("BodyText", sp(0, 120) + '<w:jc w:val="both"/>', sz(22))
style("FirstParagraph", sp(0, 120) + '<w:jc w:val="both"/>', sz(22))
style("Compact", sp(20, 20, 240), sz(17))
style("Title", sp(0, 200, 240) + '<w:jc w:val="center"/>', "<w:b/>" + sz(34))
style("Author", sp(0, 60) + '<w:jc w:val="center"/>', '<w:b w:val="0"/>' + sz(22))
style("Heading1", "<w:keepNext/>" + sp(320, 120) + '<w:outlineLvl w:val="0"/>', "<w:b/>" + sz(28))
style("Heading2", "<w:keepNext/>" + sp(240, 100) + '<w:outlineLvl w:val="1"/>', "<w:b/>" + sz(24))
style("Heading4", "<w:keepNext/>" + sp(160, 60) + '<w:outlineLvl w:val="3"/>', "<w:b/><w:i/>" + sz(22))
style("TableCaption", "<w:keepNext/>" + sp(240, 80, 240), '<w:i w:val="0"/>' + sz(19))
style("ImageCaption", sp(60, 240, 240), '<w:i w:val="0"/>' + sz(19))
style("CaptionedFigure", "<w:keepNext/>" + '<w:jc w:val="center"/>')
bd = "".join(f'<w:{k} w:val="single" w:sz="6" w:space="5" w:color="000000"/>' for k in ("top", "left", "bottom", "right"))
style("BlockText", f"<w:pBdr>{bd}</w:pBdr>" + sp(160, 200) + '<w:ind w:left="120" w:right="120"/><w:jc w:val="both"/>', sz(22))
style("Bibliography", sp(0, 100, 240) + '<w:ind w:left="400" w:hanging="400"/>', sz(20))
F["word/styles.xml"] = s.encode()
with zipfile.ZipFile(ref, "w", zipfile.ZIP_DEFLATED) as z:
    for n, d in F.items():
        z.writestr(n, d)

out = R / "work/tex/main.docx"
subprocess.run([PANDOC, "paper.tex", "-f", "latex", "--metadata-file=meta.yaml", "--citeproc", f"--bibliography={R}/paper/emse/references.bib",
                f"--csl={R}/work/tools/csl/springer.csl", "--reference-doc=reference.docx", "-o", out], check=True, cwd=W)

# page set-up, table widths and rules
with zipfile.ZipFile(out) as z:
    F = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
d = F["word/document.xml"].decode()
d = re.sub(r"<w:sectPr\b.*?</w:sectPr>|<w:sectPr ?/>", "", d, flags=re.S)
d = d.replace("</w:body>", '<w:sectPr><w:footerReference w:type="default" r:id="rIdPageNo"/><w:pgSz w:w="11906" w:h="16838"/>'
              '<w:pgMar w:top="1440" w:right="1304" w:bottom="1440" w:left="1304" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body>')
WIDTH = 9298
COLS = {1: (14, 9, 9, 13, 9, 9, 12, 10, 10), 2: (18, 54, 7, 7, 7, 7), 3: (15, 25, 9, 8, 18, 10, 15), 4: (25, 15, 15.5, 15, 15, 15),
        5: (28, 15, 12, 25, 10, 9), 6: (26, 10, 11, 10, 10, 12, 10, 11), 7: (34, 22, 22, 22), 8: (20, 17, 17, 17, 15, 15), 9: (28, 15, 12, 25, 10, 9),
        10: (42, 28, 14, 16), 11: (9, 7, 6, 9.5, 7, 8, 6, 8, 9.5, 7, 8, 6, 9.5)}


def fix_table(m):
    """full text width, fixed columns, rules above and below"""
    fix_table.n += 1
    w = [round(WIDTH * x / sum(COLS[fix_table.n])) for x in COLS[fix_table.n]]
    x = m[0]
    if x.count("<w:gridCol") != len(w):
        raise SystemExit(f"table {fix_table.n}: {x.count('<w:gridCol')} columns")
    x = re.sub(r"<w:tblGrid>.*?</w:tblGrid>", "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{k}"/>' for k in w) + "</w:tblGrid>", x, flags=re.S)
    x = re.sub(r"<w:tblW [^>]*/>", f'<w:tblW w:type="dxa" w:w="{WIDTH}"/>', x)
    x = re.sub(r"<w:tblLayout [^>]*/>", "", x)
    rule = '<w:tblBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/><w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/></w:tblBorders><w:tblLayout w:type="fixed"/>'
    x = re.sub(r"(<w:tblPr>.*?)(<w:tblLook )", lambda q: q[1] + rule + q[2], x, count=1, flags=re.S)

    def row(q):
        i = 0

        def cell(c):
            nonlocal i
            k = int(g[1]) if (g := re.search(r'<w:gridSpan w:val="(\d+)"', c[0])) else 1
            width = f'<w:tcW w:w="{sum(w[i:i + k])}" w:type="dxa"/>'
            i += k
            y = re.sub(r"<w:tcW [^>]*/>", "", c[0])
            return y.replace("<w:tcPr>", "<w:tcPr>" + width, 1) if "<w:tcPr>" in y else re.sub(r"<w:tcPr ?/>|(?<=<w:tc>)", f"<w:tcPr>{width}</w:tcPr>", y, count=1)
        return re.sub(r"<w:tc>.*?</w:tc>", cell, q[0], flags=re.S)
    return re.sub(r"<w:tr\b.*?</w:tr>", row, x, flags=re.S)


fix_table.n = 0
d = re.sub(r"<w:tbl>.*?</w:tbl>", fix_table, d, flags=re.S)
d = re.sub(r'(</w:tbl>\s*<w:p>\s*<w:pPr>\s*<w:pStyle w:val="(?:FirstParagraph|BodyText)" ?/>)', r'\1<w:spacing w:before="200" w:after="120"/>', d)


def equation(m):
    """display equation and its number in a borderless table"""
    c = lambda w, x: f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>{x}</w:tc>'
    num = f'<w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:t>({m[2]})</w:t></w:r></w:p>'
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{WIDTH}" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="800"/>'
            f'<w:gridCol w:w="{WIDTH - 1600}"/><w:gridCol w:w="800"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr>'
            + c(800, "<w:p/>") + c(WIDTH - 1600, m[1]) + c(800, num) + "</w:tr></w:tbl>")


d, k = re.subn(r"(<w:p>(?:(?!</w:p>).)*?<m:oMathPara>(?:(?!</w:p>).)*?</w:p>)\s*<w:p>(?:(?!</w:p>).)*?EQNUM(\d)(?:(?!</w:p>).)*?</w:p>", equation, d, flags=re.S)
if k != 7 or "EQNUM" in d:
    raise SystemExit(f"{k} equations numbered")


def todo(m):
    """mark only the open places"""
    head = '<w:r><w:rPr>%s<w:lang w:val="en-GB" /></w:rPr><w:t xml:space="preserve">'
    parts = re.split(r"(TODO(?:@TODO| \(.*\))?)", m[1])
    return "".join(head % ('<w:highlight w:val="yellow"/>' if i % 2 else "") + q + "</w:t></w:r>" for i, q in enumerate(parts) if q)


d = re.sub(r'<w:r><w:rPr><w:lang w:val="en-GB" /></w:rPr><w:t xml:space="preserve">([^<]*TODO[^<]*)</w:t></w:r>', todo, d)
F["word/document.xml"] = d.encode()
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
F["word/footerPageNo.xml"] = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
                              '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
                              '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>').encode()
F["word/_rels/document.xml.rels"] = F["word/_rels/document.xml.rels"].replace(b"</Relationships>",
    b'<Relationship Id="rIdPageNo" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footerPageNo.xml"/></Relationships>')
F["[Content_Types].xml"] = F["[Content_Types].xml"].replace(b"</Types>", b'<Default Extension="png" ContentType="image/png"/></Types>').replace(b"</Types>",
    b'<Override PartName="/word/footerPageNo.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n, x in F.items():
        z.writestr(n, x)
print(out, out.stat().st_size // 1024, "KB")
