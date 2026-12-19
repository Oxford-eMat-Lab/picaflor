"""Read cell values from an .xlsm/.xlsx without openpyxl (stdlib zip + XML). CLI: python -m picaflor_s.xlsm book.xlsm Sheet!A1 Sheet!A1:C5"""
import re, sys, zipfile
import xml.etree.ElementTree as ET
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}

def load(path):
    """Read every sheet of an .xlsx/.xlsm workbook: {sheet name: {cell reference: value}} (saved values, no formulas)."""
    z = zipfile.ZipFile(path)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid = {r.get("Id"): r.get("Target") for r in rels}
    sheets = {}
    for s in wb.find("m:sheets", NS):
        target = rid[s.get("{%s}id" % NS["r"])]
        if target.startswith("/"):            # absolute part name (e.g. files written by openpyxl)
            target = target.lstrip("/")
        target = target if target.startswith("xl/") else "xl/" + target
        cells = {}
        for c in ET.fromstring(z.read(target)).iter("{%s}c" % NS["m"]):
            v = c.find("m:v", NS)
            t = c.get("t")
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
            elif v is None:
                continue
            elif t == "s":
                val = ss[int(v.text)]
            elif t in ("str", "e"):
                val = v.text
            elif t == "b":
                val = bool(int(v.text))
            else:
                val = float(v.text)
            cells[c.get("r")] = val
        sheets[s.get("name")] = cells
    return sheets

def col2n(c):
    """Column letters to a 1-based column number ("A" -> 1, "AA" -> 27)."""
    n = 0
    for ch in c:
        n = n * 26 + ord(ch) - 64
    return n

def n2col(n):
    """1-based column number to column letters."""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s

def get(sheets, ref):
    """Value of "Sheet!A1", or a list of rows for a range "Sheet!A1:C5" (missing cells are None)."""
    sh, rng = ref.split("!")
    m = re.match(r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$", rng)
    c1, r1, c2, r2 = m.group(1), int(m.group(2)), m.group(3), m.group(4)
    if not c2:
        return sheets[sh].get(rng)
    return [[sheets[sh].get(f"{n2col(c)}{r}") for c in range(col2n(c1), col2n(c2) + 1)] for r in range(r1, int(r2) + 1)]

if __name__ == "__main__":
    s = load(sys.argv[1])
    for ref in sys.argv[2:]:
        print(ref, "=", get(s, ref))
