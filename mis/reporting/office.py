"""Dependency-free DOCX and PPTX renderers for the shared report package.

The OOXML packages intentionally use simple, editable paragraphs, tables and
text boxes. They preserve report content without adding an office-library
dependency; advanced themes/charts can be added if the presentation spec grows.
"""
from __future__ import annotations

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape

from .package import ReportPackage


def _text(value) -> str:
    if value is None:
        return ""
    try:
        if value != value:  # NaN
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def _sections(package: ReportPackage):
    return [(name, frame) for name, frame in package.to_frames().items()]


def _metadata(package: ReportPackage) -> list[tuple[str, str]]:
    return [("Report Run ID", package.context.report_run_id), *[
        (key, _text(value)) for key, value in package.context.to_dict().items()
    ]]


def _docx_paragraph(text: str, *, style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def _docx_table(headers, rows) -> str:
    all_rows = [headers, *rows]
    # A4 landscape width minus 720-twip left/right margins.
    cell_width = 15398 // max(len(headers), 1)
    parts = ['<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="15398" w:type="dxa"/></w:tblPr>']
    for row_index, row in enumerate(all_rows):
        parts.append("<w:tr>")
        for value in row:
            fill = '<w:shd w:fill="1F4E78"/>' if row_index == 0 else ""
            color = '<w:color w:val="FFFFFF"/>' if row_index == 0 else ""
            parts.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{cell_width}" w:type="dxa"/>' + fill +
                '</w:tcPr><w:p><w:r><w:rPr><w:sz w:val="16"/>' + color +
                '</w:rPr><w:t xml:space="preserve">' + escape(_text(value)) +
                '</w:t></w:r></w:p></w:tc>'
            )
        parts.append("</w:tr>")
    parts.append("</w:tbl>")
    return "".join(parts)


def render_docx(package: ReportPackage) -> bytes:
    """Create an editable Word report using only Python's standard library."""
    body = [
        _docx_paragraph("MIS Studio — Management Information Report", style="Title"),
        _docx_paragraph(package.context.entity_name or "Entity not supplied", style="Subtitle"),
        _docx_paragraph(package.context.period_label or "Reporting period not supplied", style="Subtitle"),
        _docx_paragraph("DRAFT — NOT FOR FILING OR SIGN-OFF", style="Subtitle"),
        _docx_paragraph("Report metadata", style="Heading1"),
        _docx_table(["Field", "Value"], _metadata(package)),
    ]
    for name, frame in _sections(package):
        body.append(_docx_paragraph(name, style="Heading1"))
        if frame.empty:
            body.append(_docx_paragraph("No rows available."))
            continue
        headers = [_text(column) for column in frame.columns]
        rows = [[_text(value) for value in row] for row in frame.itertuples(index=False, name=None)]
        body.append(_docx_table(headers, rows))
    body.append('<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/><w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720"/></w:sectPr>')
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>' + "".join(body) + '</w:body></w:document>'
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
        '<w:rPr><w:sz w:val="20"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/>'
        '<w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/>'
        '<w:rPr><w:sz w:val="22"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>'
        '<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style></w:styles>'
    )
    comparative_frame = package.to_frames().get("Comparatives")
    if comparative_frame is not None and {"Presentation Line", "Current Period", "Previous Period"}.issubset(comparative_frame.columns):
        chart_rows = []
        for row in comparative_frame.itertuples(index=False):
            record = dict(zip(comparative_frame.columns, row))
            label = _text(record.get("Presentation Line")).replace("\t", " ")
            current, previous = record.get("Current Period"), record.get("Previous Period")
            try:
                float(current)
                float(previous)
            except (TypeError, ValueError):
                continue
            chart_rows.append(f"{label}\t{current}\t{previous}")
        if chart_rows:
            slides.append(("Comparative movements", chart_rows[:6]))
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '</Types>'
        ))
        archive.writestr("_rels/.rels", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>'
        ))
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", styles)
        archive.writestr("word/_rels/document.xml.rels", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>'
        ))
    return out.getvalue()


def _ppt_text_shape(shape_id: int, text: str, y: int, *, title: bool = False) -> str:
    size = "2600" if title else "1400"
    bold = ' b="1"' if title else ""
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="Text {shape_id}"/>'
        '<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="500000" y="{y}"/><a:ext cx="11200000" cy="550000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"><a:normAutofit/></a:bodyPr><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" sz="{size}"{bold}></a:rPr>'
        f'<a:t>{escape(text)}</a:t></a:r><a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>'
    )


def _ppt_columns(name: str, columns) -> list[str]:
    preferred = {
        "Summary": ["Metric", "Amount"],
        "Balance Sheet": ["Particulars", "Presentation Line", "Note Group", "Sub-note Group", "Current / Non-current", "Amount", "Source References"],
        "Profit and Loss": ["Particulars", "Presentation Line", "Note Group", "Sub-note Group", "Amount", "Source References"],
        "Comparatives": ["Presentation Line", "Current Period", "Previous Period", "Variance", "Variance %", "Current Source References", "Comparative Source References"],
        "Ratios": ["Ratio / KPI", "Current", "Comparative", "Unit", "Formula", "Status"],
        "Evidence & Review": ["Type", "Observation / Metric", "Value", "Formula / Rule", "Period", "Source References", "Reviewer Status"],
        "Exceptions": ["Period", "Ledger Code", "Ledger Name", "Source Sheet", "Source Row", "Closing Net", "Reason"],
    }
    selected = preferred.get(name, list(columns)[:8])
    return [column for column in selected if column in columns]


def _ppt_grid_cell(
    shape_id: int, text: str, x: int, y: int, width: int, height: int, *,
    header: bool = False, fill: str | None = None, line: str = "D9E2F3",
    font_size: int = 900, color: str = "17365D", align: str = "l",
) -> str:
    """Create one editable, bordered PowerPoint table cell."""
    fill = fill or ("1F4E78" if header else "FFFFFF")
    color = "FFFFFF" if header else color
    bold = ' b="1"' if header else ""
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="Cell {shape_id}"/>'
        '<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{width}" cy="{height}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
        f'<a:ln w="6350"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln></p:spPr>'
        '<p:txBody><a:bodyPr wrap="square" lIns="35000" rIns="35000" tIns="15000" bIns="15000" anchor="ctr"><a:normAutofit/></a:bodyPr>'
        f'<a:lstStyle/><a:p><a:pPr algn="{align}"/><a:r><a:rPr lang="en-US" sz="{font_size}"{bold}>'
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr><a:t>{escape(text)}</a:t></a:r>'
        '<a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>'
    )


def _ppt_bar_shape(shape_id: int, x: int, y: int, width: int, height: int, fill: str) -> str:
    """Create an editable filled rectangle used by the comparative bar chart."""
    if width <= 0:
        return ""
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="Bar {shape_id}"/>'
        '<p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{width}" cy="{height}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>'
    )


def _ppt_comparison_chart_shapes(shape_id: int, rows: list[str]) -> list[str]:
    """Build an editable paired horizontal bar chart from comparative report rows."""
    parsed = []
    for row in rows[:6]:
        parts = row.split("\t", 2)
        if len(parts) != 3:
            continue
        try:
            current, previous = float(parts[1]), float(parts[2])
        except (TypeError, ValueError):
            continue
        if not (current == current and previous == previous and abs(current) != float("inf") and abs(previous) != float("inf")):
            continue
        parsed.append((parts[0], current, previous))
    if not parsed:
        return []
    maximum = max(max(abs(current), abs(previous)) for _, current, previous in parsed) or 1.0
    baseline = 6_100_000
    max_bar_width = 2_450_000
    scale = max_bar_width / maximum
    shapes = [
        _ppt_grid_cell(shape_id, "Current period", 500_000, 850_000, 1_600_000, 300_000, fill="FFFFFF", line="FFFFFF", font_size=950),
        _ppt_grid_cell(shape_id + 1, "Previous period", 2_200_000, 850_000, 1_700_000, 300_000, fill="FFFFFF", line="FFFFFF", font_size=950),
        _ppt_bar_shape(shape_id + 2, 1_950_000, 935_000, 140_000, 110_000, "1F4E78"),
        _ppt_bar_shape(shape_id + 3, 3_900_000, 935_000, 140_000, 110_000, "A5A5A5"),
    ]
    next_id = shape_id + 4
    for index, (label, current, previous) in enumerate(parsed):
        y = 1_350_000 + index * 820_000
        shapes.append(_ppt_grid_cell(next_id, label, 500_000, y, 2_500_000, 600_000, fill="F2F5F9", line="FFFFFF", font_size=950))
        next_id += 1
        for value, bar_y, fill in ((current, y + 70_000, "1F4E78"), (previous, y + 310_000, "A5A5A5")):
            bar_width = max(1, int(abs(value) * scale))
            bar_x = baseline if value >= 0 else baseline - bar_width
            shapes.append(_ppt_bar_shape(next_id, bar_x, bar_y, bar_width, 130_000, fill))
            next_id += 1
        shapes.append(_ppt_grid_cell(
            next_id, f"Current: {current:,.2f} | Previous: {previous:,.2f}",
            8_750_000, y, 2_950_000, 600_000, fill="FFFFFF", line="FFFFFF", font_size=850,
        ))
        next_id += 1
    return shapes


def render_pptx(package: ReportPackage) -> bytes:
    """Create an editable PowerPoint deck with one slide per report section."""
    slides = [("Executive overview", [
        package.context.entity_name or "Entity not supplied",
        package.context.period_label or "Reporting period not supplied",
        "DRAFT — NOT FOR FILING OR SIGN-OFF",
        "Report Run ID: " + package.context.report_run_id,
    ])]
    provenance = [f"{key}: {value}" for key, value in _metadata(package)]
    for start in range(0, len(provenance), 10):
        part = start // 10 + 1
        slides.append((f"Report provenance {part}", provenance[start:start + 10]))
    for name, frame in _sections(package):
        selected = _ppt_columns(name, list(frame.columns))
        headers = [_text(column) for column in selected]
        positions = [frame.columns.get_loc(column) for column in selected]
        rows = list(frame.itertuples(index=False, name=None))
        chunks = [rows[start:start + 10] for start in range(0, len(rows), 10)] or [[]]
        for part, chunk in enumerate(chunks, start=1):
            lines = ["No rows available."] if frame.empty else [" | ".join(headers)]
            lines.extend(" | ".join(_text(row[position]) for position in positions) for row in chunk)
            slide_title = name if len(chunks) == 1 else f"{name} ({part})"
            slides.append((slide_title, lines))
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
            '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
            '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
            '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
            + "".join(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' for i in range(1, len(slides)+1))
            + '</Types>'
        ))
        archive.writestr("_rels/.rels", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
            '</Relationships>'
        ))
        slide_ids = "".join(f'<p:sldId id="{255+i}" r:id="rId{i}"/>' for i in range(1, len(slides)+1))
        archive.writestr("ppt/presentation.xml", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rIdMaster"/></p:sldMasterIdLst>'
            f'<p:sldIdLst>{slide_ids}</p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000" type="wide"/><p:notesSz cx="6858000" cy="9144000"/>'
            '</p:presentation>'
        ))
        rels = [
            '<Relationship Id="rIdMaster" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
        ] + [
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
            for i in range(1, len(slides)+1)
        ]
        archive.writestr("ppt/_rels/presentation.xml.rels", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(rels) + '</Relationships>'
        ))
        archive.writestr("ppt/slideMasters/slideMaster1.xml", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld>'
            '<p:clrMap accent1="4F81BD" accent2="C0504D" accent3="9BBB59" accent4="8064A2" accent5="4BACC6" accent6="F79646" bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" folHlink="hlink" hlink="folHlink"/>'
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles/></p:sldMaster>'
        ))
        archive.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
            '</Relationships>'
        ))
        archive.writestr("ppt/slideLayouts/slideLayout1.xml", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
            '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
        ))
        archive.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
            '</Relationships>'
        ))
        archive.writestr("ppt/theme/theme1.xml", (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="MIS Studio">'
            '<a:themeElements><a:clrScheme name="MIS"><a:dk1><a:srgbClr val="17365D"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="1F4E78"/></a:dk2><a:lt2><a:srgbClr val="F2F2F2"/></a:lt2><a:accent1><a:srgbClr val="1F4E78"/></a:accent1><a:accent2><a:srgbClr val="C0504D"/></a:accent2><a:accent3><a:srgbClr val="9BBB59"/></a:accent3><a:accent4><a:srgbClr val="8064A2"/></a:accent4><a:accent5><a:srgbClr val="4BACC6"/></a:accent5><a:accent6><a:srgbClr val="F79646"/></a:accent6><a:hlink><a:srgbClr val="0000FF"/></a:hlink><a:folHlink><a:srgbClr val="800080"/></a:folHlink></a:clrScheme><a:fontScheme name="MIS"><a:majorFont><a:latin typeface="Aptos Display"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="MIS"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:gradFill rotWithShape="1"><a:gsLst><a:gs pos="0"><a:schemeClr val="phClr"/></a:gs><a:gs pos="100000"><a:schemeClr val="phClr"/></a:gs></a:gsLst><a:lin ang="0" scaled="1"/></a:gradFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="6350" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/><a:miter lim="800000"/></a:ln><a:ln w="12700" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/><a:miter lim="800000"/></a:ln><a:ln w="19050" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/><a:miter lim="800000"/></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>'
        ))
        for index, (title, lines) in enumerate(slides, start=1):
            shapes = [_ppt_text_shape(2, title, 350000, title=True)]
            if title == "Comparative movements":
                shapes.extend(_ppt_comparison_chart_shapes(10, lines))
            elif len(lines) > 1 and " | " in lines[0]:
                table_rows = [lines[0].split(" | ")]
                table_rows.extend(line.split(" | ", len(table_rows[0]) - 1) for line in lines[1:])
                column_count = len(table_rows[0])
                cell_width = 11200000 // max(column_count, 1)
                for row_index, row in enumerate(table_rows):
                    for column_index in range(column_count):
                        value = row[column_index] if column_index < len(row) else ""
                        shapes.append(_ppt_grid_cell(
                            10 + row_index * column_count + column_index,
                            value, 500000 + column_index * cell_width,
                            1050000 + row_index * 450000, cell_width, 450000,
                            header=row_index == 0,
                            fill="1F4E78" if row_index == 0 else ("F2F5F9" if row_index % 2 else "FFFFFF"),
                            font_size=850,
                        ))
            else:
                for line_index, line in enumerate(lines[:11], start=1):
                    shapes.append(_ppt_text_shape(line_index + 2, line, 1100000 + line_index * 450000))
            slide_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
                + "".join(shapes) + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
            )
            archive.writestr(f"ppt/slides/slide{index}.xml", slide_xml)
            archive.writestr(f"ppt/slides/_rels/slide{index}.xml.rels", (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                '</Relationships>'
            ))
    return out.getvalue()
