"""Build the quarterly investor report as a Word file, on the model of the previous quarter's report.

The previous report (uploaded on the fund) is the template: its cover, fund information, logos, page layout
and disclaimer stay as they are. The app rewrites what changes every quarter:

- the quarter and the quarter-end date everywhere (cover, headers, footers, tables);
- the executive summary, between "Dear Investor," and "Kind regards,";
- the investments of the quarter and the key highlights;
- the figures of the Fund Summary table;
- the Portfolio Valuation table, one row per investment, with the total;
- the company updates (the logo of a company already in the previous report is kept).

Sections are found by their headings, so the template must keep them: "Dear Investor,", "Kind regards,",
"Investments in the Quarter", "Key highlights", "Fund Information", "Fund Summary", "Portfolio Valuation",
"Companies Update(s)" and "Disclaimer".
"""

import copy
import re
from datetime import date
from io import BytesIO

from docx import Document as WordDocument
from docx.oxml.ns import qn

from .fund_report import quarter_investments, valuation
from .reports import period_label

W_P, W_R, W_T, W_TBL, W_TR, W_TC = (qn("w:p"), qn("w:r"), qn("w:t"), qn("w:tbl"), qn("w:tr"), qn("w:tc"))
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
NUMBER_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


class TemplateError(Exception):
    """The template does not have the structure the report needs."""


# --- Small XML helpers ------------------------------------------------------------------------------------

def p_text(p):
    return "".join(t.text or "" for t in p.iter(W_T))


def set_p_text(p, text, bold=None, italic=None):
    """Replace the text of a paragraph, keeping the format of its first text run and dropping the others.
    Drawings (logos) in the paragraph are kept."""
    runs = [r for r in p.findall(W_R) if r.find(W_T) is not None]
    proto = runs[0] if runs else None
    for r in runs:
        p.remove(r)
    run = copy.deepcopy(proto) if proto is not None else p.makeelement(W_R, {})
    for child in list(run):
        if child.tag != qn("w:rPr"):
            run.remove(child)
    if bold is not None or italic is not None:
        rpr = run.find(qn("w:rPr"))
        if rpr is None:
            rpr = run.makeelement(qn("w:rPr"), {})
            run.insert(0, rpr)
        for tag, on in ((("w:b", "w:bCs"), bold), (("w:i", "w:iCs"), italic)):
            if on is None:
                continue
            for t in tag:
                for el in rpr.findall(qn(t)):
                    rpr.remove(el)
                if on:
                    rpr.append(rpr.makeelement(qn(t), {}))
    for el in run.findall(qn("w:rPr") + "/" + qn("w:highlight")):
        el.getparent().remove(el)
    t = run.makeelement(W_T, {})
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    run.append(t)
    p.append(run)
    return p


def add_run(p, text, bold=False, proto_run=None):
    run = copy.deepcopy(proto_run) if proto_run is not None else p.makeelement(W_R, {})
    for child in list(run):
        if child.tag != qn("w:rPr"):
            run.remove(child)
    rpr = run.find(qn("w:rPr"))
    if rpr is None:
        rpr = run.makeelement(qn("w:rPr"), {})
        run.insert(0, rpr)
    for tag in ("w:b", "w:bCs"):
        for el in rpr.findall(qn(tag)):
            rpr.remove(el)
        if bold:
            rpr.append(rpr.makeelement(qn(tag), {}))
    t = run.makeelement(W_T, {})
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    run.append(t)
    p.append(run)


def clone(el, text=None, **fmt):
    new = copy.deepcopy(el)
    for d in list(new.iter(qn("w:drawing"))):
        run = d
        while run is not None and run.tag != W_R:
            run = run.getparent()
        target = run if run is not None else d
        if target.getparent() is not None:
            target.getparent().remove(target)
    if text is not None:
        set_p_text(new, text, **fmt)
    return new


def has_drawing(p):
    return p.find(".//" + qn("w:drawing")) is not None


def paragraphs(body):
    return [el for el in body if el.tag == W_P]


def find(body, test, start=None, required=True, what=""):
    """First top-level paragraph after ``start`` whose text passes ``test``."""
    seen = start is None
    for el in body:
        if not seen:
            seen = el is start
            continue
        if el.tag == W_P and test(p_text(el).strip()):
            return el
    if required:
        raise TemplateError(f"The template has no paragraph {what!r}: keep the headings of the previous report.")
    return None


def between(body, first, last):
    out, inside = [], False
    for el in body:
        if el is last:
            break
        if inside:
            out.append(el)
        if el is first:
            inside = True
    return out


def split_paragraphs(text):
    return [re.sub(r"\s*\n\s*", " ", p).strip() for p in re.split(r"\n\s*\n", (text or "").strip()) if p.strip()]


def lines(text):
    return [l.strip(" -•▪\t") for l in (text or "").splitlines() if l.strip(" -•▪\t")]


def money(value):
    return "" if value is None else f"{value:,.0f}"


def mult(value):
    return "" if value is None else f"{value:.2f}x"


def ordinal(day):
    return f"{day}{'th' if 11 <= day % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')}"


def date_forms(d):
    """Ways a date is written in the reports, longest first so that replacements do not overlap."""
    month, short = MONTHS[d.month - 1], MONTHS[d.month - 1][:3]
    return [f"{ordinal(d.day)} {month} {d.year}", f"{d.day} {month} {d.year}", f"{ordinal(d.day)} {short} {d.year}",
            f"{d.day} {short} {d.year}", f"{d.day:02d}.{d.month:02d}.{d.year}", f"{d.day:02d}/{d.month:02d}/{d.year}",
            d.isoformat()]


def replace_everywhere(root, pairs):
    """Replace texts in every paragraph under ``root`` (body, text boxes, headers, footers)."""
    for p in root.iter(W_P):
        texts = list(p.iter(W_T))
        whole = "".join(t.text or "" for t in texts)
        new = whole
        for old, rep in pairs:
            new = new.replace(old, rep)
        if new == whole:
            continue
        done = True
        for t in texts:                       # first try run by run, which keeps mixed formatting
            original = t.text or ""
            changed = original
            for old, rep in pairs:
                changed = changed.replace(old, rep)
            t.text = changed
        if "".join(t.text or "" for t in texts) != new:
            done = False
        if not done:                          # the text was split across runs: put it all in the first run
            texts[0].text = new
            for t in texts[1:]:
                t.text = ""


# --- The report --------------------------------------------------------------------------------------------

def detect_period(doc):
    for p in doc.element.body.iter(W_P):
        m = re.search(r"\bQ([1-4])\s+(20\d\d)\b", p_text(p))
        if m:
            q, year = int(m.group(1)), int(m.group(2))
            month = q * 3
            return date(year, month, [31, 30, 30, 31][q - 1])
    raise TemplateError("The template does not mention its quarter (e.g. \"Q1 2026\").")


def detect_valuation_date(doc):
    for p in doc.element.body.iter(W_P):
        m = re.search(r"Portfolio Valuation \(as of ([^)]+)\)", p_text(p))
        if m:
            return m.group(1).strip()
    return None


def build(report, template_file):
    """The Word file (bytes) of ``report``, built on ``template_file`` (a path or a file object)."""
    doc = WordDocument(template_file)
    body = doc.element.body
    old_end, new_end = detect_period(doc), report.period_end
    sections = [s for s in report.sections.select_related("company").order_by("position", "company__name")
                if s.include]
    val = valuation(report.fund, new_end)
    ccy = report.fund.base_currency
    _strip_comments(doc)

    _executive_summary(body, report)
    _investments_and_highlights(body, report, sections, ccy)
    _fund_summary(doc, report)
    old_val_date = detect_valuation_date(doc)
    _valuation_table(doc, body, val)
    _company_updates(body, sections)

    # Quarter and dates last, so that the text written above is not touched by the replacements.
    pairs = [(period_label(old_end), period_label(new_end))]
    pairs += list(zip(date_forms(old_end), date_forms(new_end)))
    if old_val_date and val.valued_on:
        forms = date_forms(val.valued_on)
        new_val = forms[0] if re.search(r"\d(st|nd|rd|th) ", old_val_date) else forms[1]
        pairs.insert(0, (old_val_date, new_val))
        old_plain = re.sub(r"(\d)(st|nd|rd|th) ", r"\1 ", old_val_date)
        if old_plain != old_val_date:
            pairs.insert(1, (old_plain, date_forms(val.valued_on)[1]))
    roots = [body]
    for section in doc.sections:
        for part in (section.header, section.footer, section.first_page_header, section.first_page_footer,
                     section.even_page_header, section.even_page_footer):
            if part is not None and not part.is_linked_to_previous:
                roots.append(part._element)
    for root in roots:
        replace_everywhere(root, pairs)
    doc.core_properties.title = f"{report.fund.name} – Investor Report {period_label(new_end)}"
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def _strip_comments(doc):
    """Review comments of the previous report do not belong in the new one."""
    body = doc.element.body
    for tag in ("w:commentRangeStart", "w:commentRangeEnd"):
        for el in list(body.iter(qn(tag))):
            el.getparent().remove(el)
    for ref in list(body.iter(qn("w:commentReference"))):
        run = ref.getparent()
        run.getparent().remove(run)
    for rel in list(doc.part.rels.values()):
        if rel.reltype.endswith("/comments"):
            root = rel.target_part.element if hasattr(rel.target_part, "element") else None
            if root is not None:
                for c in list(root):
                    root.remove(c)


def _executive_summary(body, report):
    start = find(body, lambda t: t.lower().startswith("dear investor"), what="Dear Investor,")
    end = find(body, lambda t: t.lower().startswith("kind regards"), start=start, what="Kind regards,")
    old = [el for el in between(body, start, end) if el.tag == W_P]
    texts = [t for t in (p_text(p).strip() for p in old) if t]
    proto = next((p for p in old if p_text(p).strip()), None)
    if proto is None:
        raise TemplateError("The executive summary of the template is empty.")
    spacer = [p for p in old if not p_text(p).strip()][-1:]          # the empty line before "Kind regards,"
    for el in old:
        body.remove(el)
    paras = split_paragraphs(report.executive_summary) or ["[Executive summary to be written]"]
    anchor = start
    for text in paras:
        new = clone(proto, text)
        anchor.addnext(new)
        anchor = new
    for sp in spacer:
        anchor.addnext(sp)
        anchor = sp
    del texts


def _investments_and_highlights(body, report, sections, ccy):
    head = find(body, lambda t: t.lower() == "investments in the quarter", what="Investments in the Quarter")
    key = find(body, lambda t: t.lower().startswith("key highlights"), start=head, what="Key highlights")
    info = find(body, lambda t: t.lower() == "fund information", start=key, what="Fund Information")
    block = [el for el in between(body, head, key) if el.tag == W_P]
    items = [p for p in block if _is_list(p)]
    intro = next((p for p in block if p_text(p).strip() and not _is_list(p)), None)
    if intro is None or not items:
        raise TemplateError("The template has no list of investments under \"Investments in the Quarter\".")
    item_proto = items[0]
    for p in items:
        body.remove(p)
    invs = quarter_investments(report.fund, report.period_end)
    q = period_label(report.period_end)
    n = len(invs)
    word = NUMBER_WORDS[n] if n < len(NUMBER_WORDS) else str(n)
    set_p_text(intro, f"{word} investment{'s were' if n != 1 else ' was'} made during {q}" + (":" if n else "."))
    anchor = intro
    from .fund_report import round_label
    from .fx import convert

    for i, inv in enumerate(invs):
        amount = convert(inv.amount, inv.currency, ccy, inv.invest_date)
        what = " ".join(x for x in [f"{ccy} {money(amount)}" if amount is not None else
                                    f"{inv.currency} {money(inv.amount)}", round_label(inv) or "investment",
                                    f"in {MONTHS[inv.invest_date.month - 1]}"] if x)
        tail = ";" if i < n - 2 else ("; and" if i == n - 2 else ".")
        new = clone(item_proto, f"{inv.company.name} ({what}){tail}")
        anchor.addnext(new)
        anchor = new

    # Key highlights: bullets between "Key highlights" and "Fund Information".
    old = [el for el in between(body, key, info) if el.tag == W_P]
    bullets = [p for p in old if _is_list(p)]
    if not bullets:
        raise TemplateError("The template has no bullets under \"Key highlights\".")
    proto = bullets[0]
    for p in bullets:
        body.remove(p)
    texts = lines(report.highlights) or [s.highlight.strip() for s in sections if s.highlight.strip()]
    names = sorted({s.company.name for s in sections} | {_short_name(s.company.name) for s in sections}
                   | {s.company.name.split()[0] for s in sections}, key=len, reverse=True)
    anchor = key
    for text in texts or ["[Key highlights to be written]"]:
        new = clone(proto)
        proto_run = next((r for r in new.findall(W_R) if r.find(W_T) is not None), None)
        for r in [r for r in new.findall(W_R) if r.find(W_T) is not None]:
            new.remove(r)
        name = next((n for n in names if text.startswith(n + " ") or text.startswith(n + "'")), None)
        if name:
            add_run(new, name, bold=True, proto_run=proto_run)
            add_run(new, text[len(name):], proto_run=proto_run)
        else:
            add_run(new, text, proto_run=proto_run)
        anchor.addnext(new)
        anchor = new


def _is_list(p):
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        return False
    style = ppr.find(qn("w:pStyle"))
    return ppr.find(qn("w:numPr")) is not None or (style is not None and "list" in (style.get(qn("w:val")) or "").lower())


def _cell_text(tc):
    return "".join(t.text or "" for t in tc.iter(W_T)).strip()


def _set_cell(tc, text, bold=None, italic=None):
    ps = tc.findall(W_P)
    for extra in ps[1:]:
        tc.remove(extra)
    p = ps[0]
    if not [r for r in p.findall(W_R) if r.find(W_T) is not None]:
        # an empty cell: borrow the run format of the first cell of the row
        first = next((r for r in tc.getparent().iter(W_R) if r.find(W_T) is not None), None)
        if first is not None:
            p.append(copy.deepcopy(first))
    set_p_text(p, text, bold=bold, italic=italic)


def _fund_summary(doc, report):
    values = {"signed committed capital": report.committed_capital, "total drawdowns": report.drawdowns,
              "total distributions": report.distributions}
    if report.committed_capital is not None and report.drawdowns is not None:
        values["total remaining for drawdowns"] = report.committed_capital - report.drawdowns
    committed = report.committed_capital
    for table in doc.tables:
        header = [_cell_text(c._tc) for c in table.rows[0].cells] if table.rows else []
        if not any("committed capital" in h.lower() for h in header):
            continue
        for row in table.rows[1:]:
            tcs = [c._tc for c in row.cells]
            label = re.sub(r"\d+$", "", _cell_text(tcs[0])).strip().lower()
            value = values.get(label)
            if value is None or len(tcs) < 2:
                continue
            _set_cell(tcs[1], money(value))
            if len(tcs) > 2 and committed:
                _set_cell(tcs[2], f"{value / committed * 100:.0f}%")
        return


def _valuation_tables(doc):
    out = []
    for table in doc.tables:
        header = " ".join(_cell_text(c._tc) for c in table.rows[0].cells).lower() if table.rows else ""
        if "company name" in header and ("fair value" in header or "invested" in header):
            out.append(table)
    return out


def _vmerge(tc, value):
    tcpr = tc.find(qn("w:tcPr"))
    if tcpr is None:
        tcpr = tc.makeelement(qn("w:tcPr"), {})
        tc.insert(0, tcpr)
    for el in tcpr.findall(qn("w:vMerge")):
        tcpr.remove(el)
    if value is None:
        return
    el = tcpr.makeelement(qn("w:vMerge"), {qn("w:val"): value} if value else {})
    # vMerge goes after tcW/gridSpan and before borders in the schema order
    anchor = None
    for tag in ("w:gridSpan", "w:tcW", "w:cnfStyle"):
        anchor = tcpr.find(qn(tag))
        if anchor is not None:
            break
    if anchor is not None:
        anchor.addnext(el)
    else:
        tcpr.insert(0, el)


def _valuation_table(doc, body, val):
    tables = _valuation_tables(doc)
    if not tables:
        raise TemplateError("The template has no Portfolio Valuation table (header \"Company Name … Fair Value\").")
    main = tables[0]._tbl
    rows = main.findall(W_TR)
    if len(rows) < 3:
        raise TemplateError("The Portfolio Valuation table of the template needs at least two investment rows.")
    header = rows[0]
    protos = [copy.deepcopy(rows[1]), copy.deepcopy(rows[2])]       # the two shadings, alternated by company
    last_tbl = tables[-1]._tbl
    total_proto = copy.deepcopy(last_tbl.findall(W_TR)[-1])
    # Drop the continuation tables and the headings that announce them.
    for t in tables[1:]:
        tbl = t._tbl
        prev = tbl.getprevious()
        while prev is not None and prev.tag == W_P and (
                "portfolio valuation" in p_text(prev).lower() or "(cont" in p_text(prev).lower()
                or not p_text(prev).strip()):
            before = prev.getprevious()
            if prev.find(".//" + qn("w:sectPr")) is None:
                body.remove(prev)
            prev = before
        body.remove(tbl)
    for r in rows[1:]:
        main.remove(r)
    trpr = header.find(qn("w:trPr"))
    if trpr is None:
        trpr = header.makeelement(qn("w:trPr"), {})
        header.insert(0, trpr)
    if trpr.find(qn("w:tblHeader")) is None:
        trpr.append(trpr.makeelement(qn("w:tblHeader"), {}))            # repeat the header on every page

    group, last_company = -1, None
    for row in val.rows:
        first_of_company = row.company.pk != last_company
        if first_of_company:
            group += 1
            last_company = row.company.pk
        tr = copy.deepcopy(protos[group % 2])
        tcs = tr.findall(W_TC)
        fmt = {"bold": True, "italic": True} if row.is_new else {"bold": False, "italic": False}
        values = [row.company.name, row.company.country or "", row.company.sector or "",
                  f"{MONTHS[row.invested_on.month - 1][:3]} {row.invested_on.year}", row.round,
                  money(row.cost), money(row.fair_value), money(row.realized) if row.realized else "",
                  money(row.total), mult(row.multiple), ""]
        for i, tc in enumerate(tcs):
            text = values[i] if i < len(values) else ""
            if i < 3:
                _vmerge(tc, "restart" if first_of_company else "")
                if not first_of_company:
                    text = ""
                _set_cell(tc, text, bold=False, italic=False)
            else:
                _set_cell(tc, text, **fmt)
        main.append(tr)
    # Company cells that are not followed by another row of the same company need no merge.
    trs = main.findall(W_TR)[1:]
    for i, tr in enumerate(trs):
        nxt = trs[i + 1] if i + 1 < len(trs) else None
        for c in range(3):
            tc = tr.findall(W_TC)[c]
            v = tc.find(qn("w:tcPr") + "/" + qn("w:vMerge"))
            if v is not None and v.get(qn("w:val")) == "restart":
                nv = nxt.findall(W_TC)[c].find(qn("w:tcPr") + "/" + qn("w:vMerge")) if nxt is not None else None
                if nv is None or nv.get(qn("w:val")) == "restart":
                    _vmerge(tc, None)
    tcs = total_proto.findall(W_TC)
    totals = [money(val.total("cost")), money(val.total("fair_value")), money(val.total("realized")),
              money(val.total("total")), mult(val.multiple), ""]
    for tc, text in zip(tcs[-len(totals):], totals):
        _set_cell(tc, text)
    main.append(total_proto)


def _company_updates(body, sections):
    head = find(body, lambda t: t.lower().startswith("companies update") and not t[-1:].isdigit(),
                what="Companies Updates")
    intro = find(body, lambda t: bool(t), start=head, what="the introduction of the company updates")
    disclaimer = find(body, lambda t: t.lower() == "disclaimer", start=intro, what="Disclaimer")
    region = between(body, intro, disclaimer)
    # The section label just before "Disclaimer" (e.g. "Q1 2026") and its page break stay.
    tail = []
    for el in reversed(region):
        if el.tag == W_P and (not p_text(el).strip() or re.fullmatch(r"Q[1-4] \d{4}", p_text(el).strip())
                              or el.find(".//" + qn("w:sectPr")) is not None) and not has_drawing(el):
            tail.insert(0, el)
            continue
        break
    region = [el for el in region if el not in tail]
    blocks, current = [], None
    for el in region:
        text = p_text(el).strip() if el.tag == W_P else ""
        if text.startswith("▪") or text.startswith("■"):
            current = {"name": text.lstrip("▪■ ").strip(), "head": [el], "tagline": None, "body": []}
            blocks.append(current)
        elif current is not None:
            if el.tag == W_P and not text and has_drawing(el) and not current["body"] and current["tagline"] is None:
                current["head"].append(el)                    # the logo on its own line
            elif el.tag == W_P and text and current["tagline"] is None:
                current["tagline"] = el
            elif el.tag == W_P and text:
                current["body"].append(el)
    if not blocks or blocks[0]["tagline"] is None or not blocks[0]["body"]:
        raise TemplateError("The company updates of the template have no company (a line starting with \"▪\", "
                            "then the tagline and the text).")
    proto_head = next((b["head"][0] for b in blocks if not has_drawing(b["head"][0])), blocks[0]["head"][0])
    proto_tag, proto_body = blocks[0]["tagline"], blocks[0]["body"][0]
    proto_gap = next((el for el in region if el.tag == W_P and not p_text(el).strip() and not has_drawing(el)), None)
    for b in blocks:
        b["head"] = _logo_on_own_line(b["head"])
    old = {_key(b["name"]): b for b in blocks}
    for el in region:
        body.remove(el)
    anchor = intro
    for s in sections:
        items = []
        if proto_gap is not None:
            items.append(copy.deepcopy(proto_gap))
        known = old.get(_key(s.company.name)) or next(
            (b for k, b in old.items() if k and (_key(s.company.name).startswith(k) or k.startswith(_key(s.company.name)))),
            None)
        if known is not None:
            heads = [copy.deepcopy(h) for h in known["head"]]
            _set_heading(heads[0], s.company.name)
            items += heads
        else:
            items.append(_set_heading(clone(proto_head), s.company.name))
        if s.tagline.strip():
            items.append(clone(proto_tag, s.tagline.strip()))
        for text in split_paragraphs(s.body) or ["[Update to be written]"]:
            items.append(clone(proto_body, text))
        for el in items:
            anchor.addnext(el)
            anchor = el


WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"


def _inline(drawing):
    """Turn a floating picture into one that sits on its line, so the text below never wraps around it."""
    anchor = drawing.find(f"{{{WP}}}anchor")
    if anchor is None:
        return
    inline = anchor.makeelement(f"{{{WP}}}inline", {"distT": "0", "distB": "0", "distL": "0", "distR": "0"})
    for name in ("extent", "effectExtent", "docPr", "cNvGraphicFramePr"):
        el = anchor.find(f"{{{WP}}}{name}")
        if el is not None:
            inline.append(el)
    graphic = anchor.find("{http://schemas.openxmlformats.org/drawingml/2006/main}graphic")
    if graphic is not None:
        inline.append(graphic)
    drawing.replace(anchor, inline)


def _logo_on_own_line(heads):
    """[heading, logo paragraph]: the logo moved out of the heading paragraph and made inline."""
    out = []
    logo = None
    for p in heads:
        drawings = list(p.iter(qn("w:drawing")))
        if not drawings:
            out.append(p)
            continue
        if p_text(p).strip():                       # heading with the logo inside it
            logo = logo if logo is not None else p.makeelement(W_P, {})
            for d in drawings:
                run = d.getparent()
                while run.tag != W_R:
                    run = run.getparent()
                run.getparent().remove(run)
                logo.append(run)
            out.append(p)
        else:
            logo = p
    if logo is not None:
        for d in logo.iter(qn("w:drawing")):
            _inline(d)
        ppr = logo.find(qn("w:pPr"))
        if ppr is None:
            ppr = logo.makeelement(qn("w:pPr"), {})
            logo.insert(0, ppr)
        for el in ppr.findall(qn("w:spacing")):
            ppr.remove(el)
        ppr.insert(0, ppr.makeelement(qn("w:spacing"), {qn("w:before"): "40", qn("w:after"): "40"}))
        out.append(logo)
    return out


def _short_name(name):
    words = re.sub(r"\(.*?\)", "", name).split()
    legal = {"sa", "ag", "gmbh", "ltd", "inc", "llc", "sarl", "sàrl", "bv", "nv", "plc", "corp"}
    kept = [w for w in words if w.lower().strip(".,") not in legal]
    return " ".join(kept) or name


def _key(name):
    return re.sub(r"[^a-z0-9]", "", _short_name(name).lower())


def _set_heading(p, name):
    """Heading of a company: "▪  Name", keeping a logo in the same paragraph."""
    texts = list(p.iter(W_T))
    if texts:
        texts[0].text = f"▪  {_short_name(name)}"
        texts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        for t in texts[1:]:
            t.text = ""
    else:
        set_p_text(p, f"▪  {_short_name(name)}")
    return p
