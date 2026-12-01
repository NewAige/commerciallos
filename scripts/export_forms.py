#!/usr/bin/env python3
"""Write one Microsoft Forms build sheet per role from site/data/surveys.json.

Output:
  docs/surveys/<role-id>.md, one per role. Each question title starts with its
  ID in brackets, e.g. "[Q07] ...", so answers exported from Forms can be matched back
  to the question bank.
  site/downloads/all-survey-questions.docx, every question in the bank as a plain
  numbered list (A, B, C choices under multiple-choice questions, nothing under open
  ones) for Microsoft Forms "Quick import". The site links to it.
  site/downloads/role-surveys/<role-id>.docx, the same plain list for one role's survey,
  numbered 1, 2, 3 with no [Q##] prefix.
Run again whenever surveys.json changes.

    python3 scripts/export_forms.py
"""
import json, pathlib, zipfile
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
SURVEYS = json.loads((ROOT / "site" / "data" / "surveys.json").read_text())
OUT = ROOT / "docs" / "surveys"
DOWNLOADS = ROOT / "site" / "downloads"
DOCX_NAME = "all-survey-questions.docx"

FORMS_TYPE = {
    "rating": "Rating (5 levels, Number symbol)",
    "nps": "Net Promoter Score",
    "number": "Text, with Restrictions set to Number",
    "single": "Choice",
    "multi": "Choice, with Multiple answers on",
    "rank": "Ranking",
    "matrix": "Likert",
    "text": "Text",
}


def scale_text(key):
    sc = SURVEYS["scales"][key]
    labels = sc["labels"]
    if len(labels) == sc["max"] - sc["min"] + 1:
        return "; ".join(f"{sc['min'] + i} = {l}" for i, l in enumerate(labels))
    return f"{sc['min']} to {sc['max']} ({', '.join(labels)})"


def question_md(n, q):
    t = q["type"]
    kind = FORMS_TYPE[t] + (", Long answer on" if t == "text" and q.get("long") else "")
    lines = [f"**{n}. [{q['id']}] {q['text']}**", ""]
    lines.append(f"- Forms type: {kind}")
    lines.append(f"- Required: {'yes' if q['required'] else 'no'}")
    if q.get("help"):
        lines.append(f"- Subtitle: {q['help']}")
    if t == "number":
        lines.append(f"- Restriction: Between {q.get('min', 0)} and {q.get('max', '')}. Subtitle: answer in {q['unit']}.")
    if t == "rating":
        sc = SURVEYS["scales"][q["scale"]]
        lines.append(f"- Labels: low end \"{sc['labels'][0]}\", high end \"{sc['labels'][-1]}\" ({scale_text(q['scale'])})")
    if t == "nps":
        lines.append("- Labels: keep the Forms defaults (0 = Not at all likely, 10 = Extremely likely)")
    if t == "multi" and q.get("maxPick"):
        lines.append(f"- Limit: up to {q['maxPick']} choices (keep \"Pick up to {q['maxPick']}\" in the title; Forms may not enforce it)")
    if t in ("single", "multi", "rank"):
        lines.append("- Options (enter in this order):" if t != "rank" else "- Options (people drag these into order):")
        lines += [f"    - {o}" for o in q["options"]]
    if t == "matrix":
        lines.append(f"- Options (columns): {', '.join(SURVEYS['scales'][q['scale']]['labels'])}")
        lines.append("- Statements (rows):")
        lines += [f"    - {r}" for r in q["rows"]]
    return "\n".join(lines) + "\n"


def ordered_questions(role_id=None):
    """Questions in section order (stable inside a section), as the site shows them."""
    order = {s["id"]: i for i, s in enumerate(SURVEYS["sections"])}
    qs = [q for q in SURVEYS["questions"] if role_id is None or role_id in q["roles"]]
    return sorted(qs, key=lambda q: order.get(q["section"], 999))


def choices(q):
    """The answer choices to list under a question, or [] for an open answer."""
    t = q["type"]
    if t in ("single", "multi", "rank"):
        return list(q["options"])
    if t in ("rating", "matrix"):
        return list(SURVEYS["scales"][q["scale"]]["labels"])
    if t == "nps":
        sc = SURVEYS["scales"][q.get("scale", "zero10")]
        labels = sc["labels"]
        mid = [str(i) for i in range(sc["min"] + 1, sc["max"])]
        return [labels[0]] + mid + [labels[-1]]
    return []


def flat_lines(qs, prefix=True):
    """Plain lines for the Word list: "1. [Q01] Question", then "A. choice" lines.
    With prefix=False the [Q##] tag is left off ("1. Question").

    A blank line separates questions. Open and number questions have no choices.
    Likert grids cannot be written as a flat list, so they get the scale as the
    lettered choices and the statements underneath as "- " lines.
    """
    lines = []
    for n, q in enumerate(qs, 1):
        text = f"{n}. " + (f"[{q['id']}] " if prefix else "") + q["text"]
        if q.get("help"):
            text += f" {q['help']}"
        if q["type"] == "number":
            text += f" Answer in {q['unit']}."
        lines.append(text)
        for i, c in enumerate(choices(q)):
            lines.append(f"{chr(65 + i)}. {c}")
        if q["type"] == "matrix":
            lines += [f"- {r}" for r in q["rows"]]
        lines.append("")
    return lines[:-1]


def write_docx(path, lines):
    """A minimal .docx with one plain paragraph per line. Standard library only, and
    the same input always gives the same bytes, so re-running leaves git clean."""
    def para(t):
        if not t:
            return "<w:p/>"
        return f'<w:p><w:r><w:t xml:space="preserve">{escape(t)}</w:t></w:r></w:p>'
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>',
        "word/_rels/document.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>',
        "word/styles.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {ns}>'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
            '<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
            '</w:styles>',
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns}><w:body>'
            + "".join(para(t) for t in lines) + "</w:body></w:document>",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, xml in parts.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, xml)


def role_md(role):
    qs = ordered_questions(role["id"])
    group = next(g["label"] for g in SURVEYS["groups"] if g["id"] == role["group"])
    out = [
        f"# Staff questionnaire: {role['label']}",
        "",
        f"Group: {group} · Role ID: `{role['id']}` · {len(qs)} questions · about {role['estimatedMinutes']} minutes",
        "",
        "_Generated by `scripts/export_forms.py` from `site/data/surveys.json`. Do not edit by hand. See [README](README.md) for how to build the form._",
        "",
        "## Form title and description",
        "",
        f"- Title: New commercial loan system: {role['label']} survey",
        f"- Description: {SURVEYS['intro']} {role['intro']}",
        f"- Thank-you message (Settings > Customize thank you message): {SURVEYS['closing']}",
        "",
    ]
    n, current = 0, None
    for q in qs:
        if q["section"] != current:
            current = q["section"]
            sec = next(s for s in SURVEYS["sections"] if s["id"] == current)
            out += [f"## Section: {sec['title']}", ""]
            if sec.get("intro"):
                out += [f"_Section subtitle: {sec['intro']}_", ""]
        n += 1
        out.append(question_md(n, q))
    return "\n".join(out)


def readme(roles):
    rows = "\n".join(
        f"| [{r['label']}]({r['id']}.md) | `{r['id']}` | {sum(r['id'] in q['roles'] for q in SURVEYS['questions'])} | {r['estimatedMinutes']} |"
        for r in roles)
    return f"""# Staff questionnaires

One survey per role, built from the shared question bank in `site/data/surveys.json`
({len(SURVEYS['questions'])} questions). Every survey shares a common core (tenure, satisfaction, likelihood to recommend,
pain points, one thing to change, willingness to help) so answers can be compared across roles, plus questions
specific to the role.

**The project site is display-only.** It shows the questions as part of the project plan. Microsoft Forms collects
the answers. Loading the answers back into the site is optional (see the last section).

| Survey | Role ID | Questions | Minutes |
| --- | --- | --- | --- |
{rows}

These files are generated. To change a question, edit `site/data/surveys.json`, then run:

```sh
python3 scripts/export_forms.py
python3 scripts/validate.py
```

## All questions as one Word file

`site/downloads/all-survey-questions.docx` (linked from the Surveys page as **Download all questions**) lists
every question in the bank once, as a plain numbered list for Microsoft Forms **Quick import**: the question,
then `A.`, `B.`, `C.` choices for multiple-choice questions and nothing under open ones. Each question keeps its
`[Q##]` prefix. Rating and 0-10 questions list their scale points as choices. Likert grids list the scale as the
choices with the statements underneath as `-` lines; set those up as a Likert question in Forms. It is generated
along with the sheets above.

`site/downloads/role-surveys/<role-id>.docx` has the same kind of list for each role's survey on its own, numbered
1, 2, 3 with **no** `[Q##]` prefix. Because the tag is missing, answers from a form built from these files cannot be
matched back to the question bank by `scripts/import_responses.py`; use the sheets above if you want that.

## Building a form in Microsoft Forms

1. Go to forms.office.com and choose **New Form**. Use the title, description and thank-you message from the
   top of the role's sheet.
2. Add a **section** for each "Section:" heading in the sheet, with the subtitle if one is given.
3. Add each question in order. **Copy the title exactly, including the `[Q##]` prefix.** The prefix is how answers are
   matched back to the question bank; changing it breaks the import.
4. Use the Forms type listed under each question:
   - **Choice**: one answer, or turn on **Multiple answers** for "select all" and "pick up to" questions.
   - **Text** with **Restrictions > Number** (or **Between**) for number questions. Put the unit in the subtitle.
   - **Text** with **Long answer** for open comments.
   - **Rating**: 5 levels, Number symbol, with the end labels given.
   - **Likert**: enter the scale labels as options (columns) and the statements as rows.
   - **Ranking**: enter the options; people drag them into order.
   - **Net Promoter Score**: keep the 0-10 defaults.
5. Turn **Required** on where the sheet says yes.
6. Preview on a phone as well as a desktop before sending.

A quick way to make the eight forms: build one survey completely, then use **Duplicate** in Forms and delete or add
questions for the next role. Check each duplicate against its sheet.

### Recommended settings

- **Who can fill out this form:** Only people in my organization.
- **Record name:** off, so responses are anonymous. Say so in the description (it already does).
- **One response per person:** optional. It needs sign-in and prevents duplicates; with Record name off, names
  are still not stored.
- **Start date / End date:** set an end date about two weeks after sending.
- **Shuffle questions:** off. The order matters.
- The last question asks whether people want to help. Send a separate sign-up link (or ask managers) to collect
  names, so survey answers stay anonymous.

## Getting the answers out

In Forms, open **Responses > Open results in Excel** (or **Download a copy**). Each form gives one workbook.
Forms writes one column per question titled with the full question text (so the `[Q##]` prefix is kept),
multiple-choice and ranking answers as text separated by semicolons, and one column per row for Likert questions.

## Optional: loading answers into the site

`scripts/import_responses.py` reads one export and appends its rows to `site/data/survey-responses.json`
for analysis. It is not needed to run the survey.

```sh
# .xlsx needs openpyxl (pip install openpyxl); otherwise save the sheet as CSV (UTF-8) from Excel first
python3 scripts/import_responses.py --role credit-analyst "Credit Analysts survey.xlsx"
python3 scripts/import_responses.py --role cla cla-responses.csv --dry-run   # check without writing
python3 scripts/validate.py
```

- `--role` must be one of the role IDs in the table above; use the file for that role's form.
- Columns without a `[Q##]` prefix are ignored, except the Forms **ID** and **Completion time** columns.
- Re-importing the same file is safe: rows already imported (same role and Forms response ID) are skipped.
- Answers become: numbers for rating, NPS and number questions; text for single choice and open questions;
  lists for multiple choice and ranking (in ranked order); and `{{statement: score}}` for Likert questions.
  Likert labels such as "Agree" are converted to their score on the scale.
- Anything that cannot be matched is reported as a warning and left out, not guessed.
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    roles = SURVEYS["roles"]
    for r in roles:
        (OUT / f"{r['id']}.md").write_text(role_md(r))
    (OUT / "README.md").write_text(readme(roles))
    qs = ordered_questions()
    write_docx(DOWNLOADS / DOCX_NAME, flat_lines(qs))
    for r in roles:
        write_docx(DOWNLOADS / "role-surveys" / f"{r['id']}.docx", flat_lines(ordered_questions(r["id"]), prefix=False))
    print(f"wrote {len(roles)} survey sheets and README.md to {OUT.relative_to(ROOT)}/")
    print(f"wrote {len(roles)} role question lists to site/downloads/role-surveys/")
    print(f"wrote {len(qs)} questions to {(DOWNLOADS / DOCX_NAME).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
