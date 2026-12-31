"""Build and check a self-contained, synthetic lab report bundle."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

HEADINGS = ['实验目的', '实验方法', '用例与结果', '结论与限制']
COLS = ['用例', '有序数组', '目标', '预期下标', '实际下标', '判定']
FILES = {'results.json', 'report.docx', 'manifest.json'}


def validate(data):
    keys = {'title', 'objective', 'method', 'cases', 'conclusion'}
    if not isinstance(data, dict) or set(data) != keys:
        raise ValueError("Unexpected or missing fields")
    for key in keys - {'cases'}:
        if not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(f"Missing text: {key}")
    rows = data['cases']
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError("Expected 1–100 observations")
    labels = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 5:
            raise ValueError("Invalid case layout")
        if not all(isinstance(x, str) and x.strip() for x in row[:3]):
            raise ValueError("Missing case description")
        if row[0].strip() in labels:
            raise ValueError("Duplicate case name")
        labels.add(row[0].strip())
        if any(type(x) is not int for x in row[3:]):
            raise ValueError("Indices must be integers")
    return data


def matrix(data):
    return [COLS] + [[*map(str, row), '通过' if row[-1] == row[-2] else '不符']
                     for row in data['cases']]


def build(data):
    validate(data)
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin = page.right_margin = Mm(21)
    page.top_margin = page.bottom_margin = Mm(20)
    doc.core_properties.author = "LabReport Kit"
    doc.core_properties.title = data['title']
    for name, size, color in [('Normal', 11, '273B4C'), ('Heading 1', 14, '00695B'),
                              ('Title', 22, '142F45')]:
        st = doc.styles[name]
        st.font.name, st.font.size = 'Calibri', Pt(size)
        st.font.color.rgb = RGBColor.from_string(color)
        st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '微软雅黑')
        st.paragraph_format.line_spacing = 1.25
    doc.add_paragraph('算法实验报告     /     公开样例')
    doc.add_heading(data['title'], 0)
    for title, key in zip(HEADINGS, ('objective', 'method', 'cases', 'conclusion')):
        doc.add_heading(title, 1)
        if key != 'cases':
            doc.add_paragraph(data[key])
            continue
        table = doc.add_table(rows=0, cols=6)
        table.autofit = False
        widths = [30, 41, 18, 29, 29, 21]
        for col, width in zip(table.columns, widths):
            col.width = Mm(width)
        for i, values in enumerate(matrix(data)):
            row = table.add_row()
            row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
            if not i:
                row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
            for cell, text, width in zip(row.cells, values, widths):
                cell.width = Mm(width)
                bg = OxmlElement('w:shd')
                bg.set(qn('w:fill'), 'DDEEEA' if not i else ('F2F6F9' if i%2 else 'FFFFFF'))
                cell._tc.get_or_add_tcPr().append(bg)
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(5)
                run = p.add_run(text)
                run.bold, run.font.size = not i, Pt(10)
        passed = sum(r[-1] == r[-2] for r in data['cases'])
        doc.add_paragraph(f"按输入记录统计，{len(data['cases'])} 个用例中有 {passed} 个符合预期。")
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def pack(data):
    payload = {'results.json': json.dumps(data, ensure_ascii=False, indent=2).encode(),
               'report.docx': build(data)}
    manifest = {name: digest(content) for name, content in payload.items()}
    payload['manifest.json'] = json.dumps(manifest, indent=2).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, content in payload.items():
            z.writestr(name, content)
    return out.getvalue()


def check(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if len(z.namelist()) != 3 or set(z.namelist()) != FILES:
            raise ValueError("Bundle file list changed")
        if sum(i.file_size for i in z.infolist()) > 8_000_000:
            raise ValueError("Bundle too large")
        payload = {name: z.read(name) for name in FILES}
    manifest = json.loads(payload.pop('manifest.json'))
    if manifest != {k: digest(v) for k, v in payload.items()}:
        raise ValueError("File content changed")
    data = validate(json.loads(payload['results.json']))
    doc = Document(io.BytesIO(payload['report.docx']))
    titles = [p.text for p in doc.paragraphs if p.style.name == 'Heading 1']
    if titles != HEADINGS or len(doc.tables) != 1:
        raise ValueError("Unexpected section structure")
    if [[c.text for c in r.cells] for r in doc.tables[0].rows] != matrix(data):
        raise ValueError("Table differs from observations")
    return len(data['cases'])


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['build', 'check'])
    cli.add_argument('source', type=Path)
    cli.add_argument('--out', type=Path, default=Path('output'))
    args = cli.parse_args()
    try:
        if args.action == 'build':
            blob = pack(json.loads(args.source.read_text(encoding='utf-8')))
            count = check(blob)
            args.out.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                (args.out/'report.docx').write_bytes(z.read('report.docx'))
            (args.out/'bundle.zip').write_bytes(blob)
        else:
            count = check(args.source.read_bytes())
        print(f'Bundle OK: {count} observations. This checks structure, not experimental success.')
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as error:
        cli.error(str(error))
