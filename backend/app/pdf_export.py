from fpdf import FPDF


def _latin1_safe(text: str) -> str:
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u00b7": "|",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def render_resume_pdf(title: str, content_markdown: str) -> bytes:
    """Render approved-fact resume markdown into a clean PDF document."""
    pdf = FPDF()
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.epw

    for raw_line in content_markdown.splitlines():
        line = _latin1_safe(raw_line.strip())
        if not line:
            pdf.ln(3)
            continue
        pdf.set_x(pdf.l_margin)
        if line.startswith("# "):
            pdf.set_font("Helvetica", "B", 18)
            pdf.multi_cell(width, 8, line[2:].strip())
            pdf.ln(1)
        elif line.startswith("## "):
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(width, 7, line[3:].strip())
            pdf.ln(1)
        elif line.startswith("### "):
            pdf.set_font("Helvetica", "B", 11)
            pdf.multi_cell(width, 6, line[4:].strip())
        elif line.startswith("**") and line.endswith("**"):
            pdf.set_font("Helvetica", "B", 10)
            pdf.multi_cell(width, 5.5, line.strip("*").strip())
        elif line.startswith("- "):
            pdf.set_font("Helvetica", "", 10)
            pdf.multi_cell(width, 5.5, f"  - {line[2:].strip()}")
        else:
            pdf.set_font("Helvetica", "", 10)
            pdf.multi_cell(width, 5.5, line)

    pdf.ln(4)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(width, 4, _latin1_safe(f"Generated from approved profile facts | {title}"))
    return bytes(pdf.output())
