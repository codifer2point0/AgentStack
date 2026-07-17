"""
Build a printable, readable DAILY CHECKLIST from the compiled task list.

Reads TxtBot/guides/daily_task_list.md and emits:
  - TxtBot/guides/daily_checklist.html  (self-contained, print-to-PDF friendly)
  - TxtBot/guides/daily_checklist.pdf   (when fpdf2 is available; see build_pdf)

Run from repo root:
    python3 TxtBot/build_checklist.py            # HTML only
    python3 TxtBot/build_checklist.py --pdf      # HTML + PDF
"""
from __future__ import annotations

import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(REPO_ROOT, "TxtBot", "guides", "daily_task_list.md")
OUT_HTML = os.path.join(REPO_ROOT, "TxtBot", "guides", "daily_checklist.html")
OUT_PDF = os.path.join(REPO_ROOT, "TxtBot", "guides", "daily_checklist.pdf")

FIELD_RE = re.compile(r"\s*\|\s*")


def parse_task_list(md: str):
    """Return list of (section_heading, [task_dict, ...])."""
    sections = []
    cur_heading = None
    cur_tasks = []
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            if cur_heading is not None:
                sections.append((cur_heading, cur_tasks))
            cur_heading = line[3:].strip()
            cur_tasks = []
            continue
        if "|  WI:" in line or " | WI:" in line:
            parts = [p.strip() for p in FIELD_RE.split(line)]
            # parts: [action, 'WI: X', 'Form: Y', 'Limit: Z', 'Sign-off: ...']
            action = parts[0]
            wi = form = limit = ""
            for p in parts[1:]:
                if p.startswith("WI:"):
                    wi = p[3:].strip()
                elif p.startswith("Form:"):
                    form = p[5:].strip()
                elif p.startswith("Limit:"):
                    limit = p[6:].strip()
            if action:
                cur_tasks.append({"action": action, "wi": wi, "form": form, "limit": limit})
    if cur_heading is not None:
        sections.append((cur_heading, cur_tasks))
    return sections


def esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def meta_line(t: dict) -> str:
    bits = []
    if t["wi"] and t["wi"] != "not specified":
        bits.append(f"WI: {esc(t['wi'])}")
    if t["form"] and t["form"] != "not specified":
        bits.append(f"Form: {esc(t['form'])}")
    if t["limit"] and t["limit"] != "not specified":
        bits.append(f"Limit: {esc(t['limit'])}")
    return " &nbsp;·&nbsp; ".join(bits)


CSS = """
* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0;
  font-family: "Segoe UI", Helvetica, Arial, sans-serif;
  color: #111; background: #fff;
  font-size: 12px; line-height: 1.35;
}
.page {
  max-width: 800px; margin: 0 auto; padding: 18px 24px 40px;
}
header.printhead {
  border-bottom: 2px solid #222; padding-bottom: 8px; margin-bottom: 14px;
}
header.printhead h1 { font-size: 19px; margin: 0 0 2px; letter-spacing: .3px; }
header.printhead .sub { font-size: 10.5px; color: #555; margin: 0; }
.who {
  display: flex; flex-wrap: wrap; gap: 18px; margin: 10px 0 4px;
  font-size: 11px;
}
.who label { display: inline-flex; align-items: baseline; gap: 6px; }
.who .line { border-bottom: 1px solid #333; min-width: 120px; display: inline-block; }
section.block { margin: 14px 0; }
section.block > h2 {
  font-size: 13.5px; margin: 0 0 6px; padding: 3px 8px;
  background: #1f3a5f; color: #fff; border-radius: 3px;
  text-transform: uppercase; letter-spacing: .5px;
}
ul.tasks { list-style: none; margin: 0; padding: 0; }
ul.tasks li {
  display: flex; align-items: flex-start; gap: 9px;
  padding: 5px 4px; border-bottom: 1px dotted #ccc;
}
ul.tasks li .box {
  flex: 0 0 15px; width: 15px; height: 15px; margin-top: 1px;
  border: 1.6px solid #222; border-radius: 3px;
}
ul.tasks li .body { flex: 1; }
ul.tasks li .act { font-size: 12px; }
ul.tasks li .meta { font-size: 9.5px; color: #666; margin-top: 1px; font-style: italic; }
footer.note {
  margin-top: 22px; border-top: 1px solid #999; padding-top: 6px;
  font-size: 9px; color: #777;
}
@media print {
  body { font-size: 11.5px; }
  .page { padding: 0 6px; max-width: none; }
  section.block { page-break-inside: avoid; }
  ul.tasks li { page-break-inside: avoid; }
  @page { margin: 12mm; }
}
"""


def main():
    with open(SRC, "r", encoding="utf-8") as f:
        md = f.read()

    sections = parse_task_list(md)
    blocks_html = []
    total = 0
    for heading, tasks in sections:
        if not tasks:
            continue
        total += len(tasks)
        rows = []
        for t in tasks:
            meta = meta_line(t)
            meta_html = f'<div class="meta">{meta}</div>' if meta else ""
            rows.append(
                f'<li><span class="box"></span>'
                f'<span class="body"><div class="act">{esc(t["action"])}</div>{meta_html}</span></li>'
            )
        blocks_html.append(
            f'<section class="block"><h2>{esc(heading)}</h2>'
            f'<ul class="tasks">{"".join(rows)}</ul></section>'
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plating Lab - Daily Task Checklist</title>
<style>{CSS}</style>
</head>
<body>
<div class="page">
<header class="printhead">
  <h1>Plating Lab &mdash; Daily Task Checklist</h1>
  <p class="sub">Compiled from the work instructions (WI-P-0019 / WI-P-019B family). Check each item as completed. {total} items.</p>
  <div class="who">
    <label>Shift: <span class="line"></span></label>
    <label>Date: <span class="line"></span></label>
    <label>Operator: <span class="line"></span></label>
    <label>Supervisor: <span class="line"></span></label>
  </div>
</header>
{''.join(blocks_html)}
<footer class="note">
  Source: TxtBot compiled daily task list (latest WI revisions used). WI = Work Instruction, Form = NWP form number.
  Sign-off per task not specified by the work instructions; document-control signatures live on the WIs themselves.
</footer>
</div>
</body>
</html>
"""
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Wrote printable checklist (HTML) -> {OUT_HTML}")
    print(f"  sections: {len(blocks_html)}  tasks: {total}")
    if "--pdf" in sys.argv[1:]:
        try:
            build_pdf(sections, total)
        except Exception as e:
            print(f"  PDF skipped ({type(e).__name__}: {e})")


def build_pdf(sections, total):
    """Render the checklist to a print-ready PDF using fpdf2."""
    from fpdf import FPDF

    NAVY = (31, 58, 95)
    GREY = (110, 110, 110)
    INK = (20, 20, 20)

    class PDF(FPDF):
        def header(self):
            if self.page_no() == 1:
                return
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(*GREY)
            self.cell(0, 6, "Plating Lab - Daily Task Checklist (cont.)", align="R")
            self.ln(8)

        def footer(self):
            self.set_y(-12)
            self.set_font("Helvetica", "I", 7)
            self.set_text_color(*GREY)
            self.cell(0, 6, f"Page {self.page_no()}  -  compiled from WI-P-0019 / WI-P-019B work instructions", align="C")

    pdf = PDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.set_margins(14, 12, 14)
    pdf.add_page()
    pdf.set_text_color(*INK)

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, "Plating Lab - Daily Task Checklist", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*GREY)
    pdf.cell(0, 5, f"Compiled from the work instructions (WI-P-0019 / WI-P-019B family). Check each item as completed. {total} items.",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Who / header fields (handwritten blanks)
    pdf.set_text_color(*INK)
    pdf.set_font("Helvetica", "", 9)
    fields = [("Shift:", 30), ("Date:", 28), ("Operator:", 42), ("Supervisor:", 44)]
    x0 = pdf.l_margin
    y0 = pdf.get_y()
    for label, w in fields:
        pdf.set_xy(x0, y0)
        pdf.cell(w, 6, label)
        pdf.line(x0 + w - 2, y0 + 5.5, x0 + w + 26, y0 + 5.5)
        x0 += w + 28
    pdf.set_y(y0 + 9)
    pdf.ln(1)

    box = 3.4
    for heading, tasks in sections:
        if not tasks:
            continue
        # keep section header with at least one task
        if pdf.get_y() > pdf.h - 40:
            pdf.add_page()
        # Section header bar
        pdf.set_fill_color(*NAVY)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.cell(0, 6.5, "  " + heading, new_x="LMARGIN", new_y="NEXT", fill=True)
        pdf.ln(1)

        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(*INK)
        for t in tasks:
            meta = meta_line(t)
            box = 3.4
            x = pdf.l_margin
            # page-break guard: estimate needed height
            avail = pdf.w - pdf.r_margin - (x + box + 3)
            n_act = max(1, len(pdf.multi_cell(avail, 4.6, t["action"], dry_run=True,
                                              output="LINES", max_line_height=4.6)))
            n_meta = 0
            if meta:
                n_meta = max(1, len(pdf.multi_cell(avail, 3.6, meta, dry_run=True,
                                                    output="LINES", max_line_height=3.6)))
            need = 4.6 * n_act + (3.6 * n_meta + 1.0 if meta else 0) + box
            if pdf.get_y() + need > pdf.h - 16:
                pdf.add_page()

            y_top = pdf.get_y()
            # checkbox (vertically centered on first action line)
            pdf.rect(x, y_top + 0.9, box, box)
            # action block
            pdf.set_xy(x + box + 3, y_top)
            pdf.multi_cell(avail, 4.6, t["action"], new_x="LMARGIN", new_y="NEXT", max_line_height=4.6)
            if meta:
                pdf.set_font("Helvetica", "I", 7.5)
                pdf.set_text_color(*GREY)
                pdf.set_x(x + box + 3)
                pdf.multi_cell(avail, 3.6, meta, new_x="LMARGIN", new_y="NEXT", max_line_height=3.6)
                pdf.set_text_color(*INK)
                pdf.set_font("Helvetica", "", 9.5)
            y_bottom = pdf.get_y()
            # advance with breathing room
            pdf.set_y(y_bottom + 2.0)
            # light divider
            pdf.set_draw_color(220, 220, 220)
            pdf.line(pdf.l_margin, pdf.get_y() - 1.2, pdf.w - pdf.r_margin, pdf.get_y() - 1.2)
            pdf.set_draw_color(0, 0, 0)

    pdf.set_y(pdf.get_y() + 2)
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 3.6, "Source: TxtBot compiled daily task list (latest WI revisions used). WI = Work Instruction, Form = NWP form number. "
                   "Sign-off per task not specified by the work instructions; document-control signatures live on the WIs themselves.",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.output(OUT_PDF)
    print(f"Wrote printable checklist (PDF)  -> {OUT_PDF}")


if __name__ == "__main__":
    main()
