from html import escape
from pathlib import Path
import re
import sys
import unicodedata

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

root = Path(sys.argv[1])
destination = Path(sys.argv[2])
source = (root / 'docs/MANUAL.md').read_text(encoding='utf-8')
font_dir = Path('/usr/share/fonts/TTF')
for name, file in [('Fira', 'FiraSans-Regular.ttf'), ('FiraBold', 'FiraSans-Bold.ttf'),
                   ('Code', 'DejaVuSansMono.ttf'), ('Symbols', 'DejaVuSans.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(font_dir / file)))
pdfmetrics.registerFontFamily('Fira', normal='Fira', bold='FiraBold')
navy = colors.HexColor('#18283a')
muted = colors.HexColor('#41576c')
accent = colors.HexColor('#11645b')
light = colors.HexColor('#e7f2f1')
edge = colors.HexColor('#cbd8df')

def style(name, **options):
    base = dict(fontName='Fira', fontSize=10.4, leading=13.15, textColor=navy,
                spaceAfter=4, splitLongWords=True)
    base.update(options)
    return ParagraphStyle(name, **base)

body = style('Corpo')
title = style('Título', fontName='FiraBold', fontSize=29, leading=33, spaceAfter=9, keepWithNext=True)
meta = style('Versão', fontSize=11.5, leading=14, textColor=accent, spaceAfter=13, keepWithNext=True)
h2 = style('Seção', fontName='FiraBold', fontSize=20, leading=24, textColor=accent,
           spaceBefore=9, spaceAfter=7, keepWithNext=True)
h3 = style('Subseção', fontName='FiraBold', fontSize=12.5, leading=15,
           spaceBefore=8, spaceAfter=5, keepWithNext=True)
bullet = style('Lista', leftIndent=16, bulletIndent=1, spaceAfter=4)
cell = style('Célula', fontSize=10.15, leading=13, spaceAfter=0)
cell_header = style('Cabeçalho da tabela', fontName='FiraBold', fontSize=10.15,
                    leading=13, textColor=accent, spaceAfter=0)
toc = style('Índice', fontSize=10.3, leading=15, spaceAfter=0)
toc_head = style('Rótulo do índice', fontName='FiraBold', fontSize=10.3, leading=12,
                 textColor=accent, spaceAfter=0)

pattern = re.compile(r'`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)]+)\)')

def anchor(value):
    normalized = unicodedata.normalize('NFKD', value.casefold())
    return re.sub(r'[^a-z0-9-]', '', normalized.replace('. ', '-').replace(' ', '-'))

def text(value):
    return escape(value).replace('→', '<font name="Symbols">→</font>').replace('−', '<font name="Symbols">−</font>')

def markup(value):
    parts = []
    end = 0
    for match in pattern.finditer(value):
        parts.append(text(value[end:match.start()]))
        code, bold, label, link = match.groups()
        if code is not None:
            parts.append(f'<font name="Code" size="9.2" color="#234e52">{text(code)}</font>')
        elif bold is not None:
            parts.append(f'<b>{text(bold)}</b>')
        elif link.startswith('#'):
            parts.append(f'<link href="#{anchor(link[1:])}" color="#11645b">{text(label)}</link>')
        else:
            parts.append(f'<b>{text(label)}</b> ({text(link)})')
        end = match.end()
    parts.append(text(value[end:]))
    return ''.join(parts)

def paragraph(value, formatting=body):
    return Paragraph(markup(value), formatting)

def table(rows, width):
    headings = [paragraph(value, cell_header) for value in rows[0]]
    contents = [[paragraph(value, cell) for value in row] for row in rows[1:]]
    if rows[0][0] == 'Atalho no Editor':
        data = [headings * 2] + [contents[index] + contents[index + 1] for index in range(0, len(contents), 2)]
        columns = [width * fraction for fraction in (0.19, 0.31, 0.19, 0.31)]
    else:
        data = [headings, *contents]
        columns = [width * 0.32, width * 0.68]
    result = Table(data, colWidths=columns, hAlign='LEFT', repeatRows=1, spaceAfter=6)
    result.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), light),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f7f8')]),
        ('LINEBELOW', (0, 0), (-1, 0), 0.6, edge),
        ('LINEBELOW', (0, -1), (-1, -1), 0.6, edge),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 9), ('RIGHTPADDING', (0, 0), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    return result

class Manual(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        section = getattr(flowable, 'section', None)
        if section:
            self.canv.addOutlineEntry(section, anchor(section), level=0)

doc = Manual(str(destination), pagesize=A4, topMargin=56, bottomMargin=50, leftMargin=43, rightMargin=43,
             title='Manual do Stellar Monitor Studio V1.0.0', subject='Guia do usuário para AMD BC250 e ESP32-C3')
elements = []
lines = source.splitlines()
index = 0
paragraph_lines = []

def flush():
    if paragraph_lines:
        elements.append(paragraph(' '.join(paragraph_lines)))
        paragraph_lines.clear()

while index < len(lines):
    line = lines[index]
    index += 1
    if not line.strip():
        flush()
    elif line.startswith('# '):
        elements.append(paragraph(line[2:], title))
    elif line.startswith('**V1.0.0'):
        elements.append(paragraph(line, meta))
    elif line.startswith('## '):
        flush()
        section = line[3:]
        if section.split('.', 1)[0] in ('2', '6'):
            elements.append(PageBreak())
        section_paragraph = Paragraph(f'<a name="{anchor(section)}"/>{markup(section)}', h2)
        section_paragraph.section = section
        elements.append(section_paragraph)
    elif line.startswith('### '):
        flush()
        if line[4:] in ('Propriedades e dados', 'Escolher ou criar uma animação'):
            elements.append(PageBreak())
        elements.append(paragraph(line[4:], h3))
    elif line.startswith('|'):
        flush()
        rows = [[value.strip() for value in line.strip('|').split('|')]]
        while index < len(lines) and lines[index].startswith('|'):
            row = lines[index]
            index += 1
            if not re.fullmatch(r'[|\s:-]+', row):
                rows.append([value.strip() for value in row.strip('|').split('|')])
        elements.append(table(rows, doc.width))
    elif line.startswith('- [') and '](#' in line:
        flush()
        links = [line[2:]]
        while index < len(lines) and lines[index].startswith('- ['):
            links.append(lines[index][2:])
            index += 1
        rows = [[paragraph('Sumário', toc_head), '']]
        items = [paragraph(f'{number:02d} · {link}', toc) for number, link in enumerate(links, 1)]
        rows.extend([items[start:start+2] if start+1 < len(items) else [items[start], '']
                     for start in range(0, len(items), 2)])
        panel = Table(rows, colWidths=[doc.width / 2] * 2, hAlign='LEFT', spaceAfter=7)
        panel.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), light),
                                   ('SPAN', (0, 0), (1, 0)), ('LEFTPADDING', (0, 0), (-1, -1), 11),
                                   ('BOTTOMPADDING', (0, -1), (-1, -1), 8)]))
        elements.append(panel)
    elif line.startswith('- '):
        flush()
        elements.append(Paragraph(markup(line[2:]), bullet, bulletText='•'))
    elif re.match(r'^\d+\. ', line):
        flush()
        marker, item = line.split(' ', 1)
        elements.append(Paragraph(markup(item), bullet, bulletText=marker))
    else:
        paragraph_lines.append(line)
flush()

def page(canvas, doc):
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(accent)
    canvas.roundRect(43, height - 39, 19, 19, 4, fill=1, stroke=0)
    canvas.drawImage(str(root / 'assets/stellar-128.png'), 44.5, height - 37.5, 16, 16, mask='auto')
    canvas.setFont('FiraBold', 9.5)
    canvas.drawString(69, height - 33, 'STELLAR MONITOR STUDIO')
    canvas.setFont('Fira', 9.3)
    canvas.setFillColor(muted)
    canvas.drawRightString(width - 43, height - 33, 'V1.0.0')
    canvas.setStrokeColor(edge)
    canvas.line(43, height - 47, width - 43, height - 47)
    canvas.line(43, 42, width - 43, 42)
    canvas.drawString(43, 26, 'Manual do usuário')
    canvas.drawRightString(width - 43, 26, f'{doc.page:02d}')
    canvas.restoreState()

doc.build(elements, onFirstPage=page, onLaterPages=page)
