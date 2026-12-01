"""Printable kit. One page per character booklet, plus packets, host guide, and the answer."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

from copy_text import AI_LABEL, FICTION_DISCLAIMER
from model import Kit

FONTS = Path(__file__).resolve().parent / "fonts"
INK = (26, 18, 16)
CREAM = (246, 240, 230)
BURGUNDY = (122, 31, 43)
GOLD = (122, 90, 48)


def pdf_safe(text: str) -> str:
    cleaned = []
    for char in text or "":
        code = ord(char)
        if char == "\n" or char == "\t":
            cleaned.append(char)
        elif code < 32:
            continue
        elif code > 10000:
            cleaned.append(" ")
        else:
            cleaned.append(char)
    return "".join(cleaned)


class _Book(FPDF):
    def header(self):
        # Also paints pages that continue from a long section, so they are not blank white.
        self.set_fill_color(*CREAM)
        self.rect(0, 0, 210, 297, "F")
        self.set_fill_color(*BURGUNDY)
        self.rect(0, 0, 6, 297, "F")

    def footer(self):
        self.set_y(-16)
        self.set_font("Inter", "", 8)
        self.set_text_color(110, 90, 78)
        self.set_x(14)
        self.multi_cell(182, 4, pdf_safe(f"{FICTION_DISCLAIMER} {AI_LABEL}"), align="C")

    def start(self, kicker: str):
        self.add_page()
        self.set_fill_color(*BURGUNDY)
        self.rect(0, 0, 210, 20, "F")
        self.rect(0, 0, 6, 297, "F")
        self.set_text_color(*CREAM)
        self.set_font("SpaceGrotesk", "B", 11)
        self.set_xy(12, 6)
        self.cell(180, 8, pdf_safe(kicker), align="L")
        self.set_y(28)
        self.set_text_color(*INK)

    def notes(self):
        if self.get_y() > 210:
            return
        self.set_y(214)
        self.label("Your notes")
        self.set_draw_color(*GOLD)
        y = self.get_y() + 4
        for step in range(5):
            self.line(14, y + step * 9, 196, y + step * 9)

    def title_line(self, text: str, size: int = 22):
        self.set_x(14)
        self.set_font("SpaceGrotesk", "B", size)
        self.set_text_color(*BURGUNDY)
        self.multi_cell(182, size * 0.42, pdf_safe(text))
        self.ln(1)

    def label(self, text: str):
        self.set_x(14)
        self.set_font("SpaceGrotesk", "B", 11)
        self.set_text_color(*GOLD)
        self.multi_cell(182, 5, pdf_safe(text))

    def body(self, text: str, size: int = 11):
        self.set_x(14)
        self.set_font("Inter", "", size)
        self.set_text_color(*INK)
        self.multi_cell(182, 5.1, pdf_safe(text))
        self.ln(1.2)


def _fonts(pdf: _Book) -> None:
    regular = FONTS / "Inter-Regular.ttf"
    bold = FONTS / "Inter-Bold.ttf"
    display = FONTS / "SpaceGrotesk-Medium.ttf"
    display_bold = FONTS / "SpaceGrotesk-Bold.ttf"
    if regular.is_file():
        pdf.add_font("Inter", "", str(regular))
        pdf.add_font("Inter", "B", str(bold if bold.is_file() else regular))
        pdf.add_font("SpaceGrotesk", "", str(display if display.is_file() else regular))
        pdf.add_font("SpaceGrotesk", "B", str(display_bold if display_bold.is_file() else regular))
    else:
        pdf.add_font("Inter", "", "Helvetica")
        pdf.add_font("SpaceGrotesk", "", "Helvetica")


def document_lines(kit: Kit) -> list[str]:
    """Every string the PDF draws, in order. Tests read this. The PDF draws the same fields."""
    tone = "Naughty tone. Adults 18+." if kit.skeleton.tone == "adult" else "Less naughty tone. Adults 18+."
    lines = [
        "Whodunit Night",
        kit.skeleton.theme_title,
        tone,
        kit.disclaimer,
        kit.ai_label,
        "Print the booklets single-sided. Hand each player only their own page.",
        kit.opening,
    ]
    for sheet in kit.sheets:
        lines.extend(
            [
                "CHARACTER BOOKLET",
                sheet.role_name,
                f"Played by {sheet.played_by}" if sheet.played_by else "",
                sheet.hook,
                "Costume",
                sheet.costume,
                "What you want",
                sheet.want,
                "Your secret",
                sheet.secret,
                "What you know",
                sheet.knows,
                "How to play it",
                sheet.delivery,
                sheet.trait_line,
            ]
        )
    for packet in kit.packets:
        lines.append(f"CLUE PACKET for {packet.role_name}")
        if packet.played_by:
            lines.append(f"Played by {packet.played_by}")
        lines.append("Read only the current round.")
        for number, notes in packet.rounds:
            lines.append(f"Round {number}")
            lines.extend(notes)
    for title, body in kit.host_sections:
        lines.extend([title, body])
    lines.append("SOLUTION")
    lines.append(kit.reveal_script)
    lines.extend(kit.solution_steps)
    return [line for line in lines if line]


def build_pdf(kit: Kit) -> bytes:
    pdf = _Book(format="A4")
    marks: list[tuple[str, int, int]] = []

    def mark(label: str, start: int) -> None:
        marks.append((label, start, pdf.page_no()))

    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(14, 14, 14)
    _fonts(pdf)
    pdf.set_title("Whodunit Night")
    tone = "Naughty tone · adults 18+" if kit.skeleton.tone == "adult" else "Less naughty tone · adults 18+"

    start = pdf.page_no() + 1
    pdf.start("WHODUNIT NIGHT")
    pdf.title_line("Whodunit Night", 26)
    pdf.title_line(kit.skeleton.theme_title, 16)
    pdf.body(tone)
    pdf.body(f"{len(kit.sheets)} players. Three rounds. One answer.")
    pdf.body("Print single-sided. Hand each player only their character page, and keep the host pages until the vote.")
    pdf.label("Cast")
    for sheet in kit.sheets:
        who = sheet.played_by or "the table"
        pdf.body(f"{sheet.role_name} — played by {who}. {sheet.hook}")
    pdf.body(kit.disclaimer)
    pdf.body(kit.ai_label)
    mark("cover", start)

    start = pdf.page_no() + 1
    pdf.start("OPENING · READ THIS ALOUD")
    pdf.title_line("The opening", 18)
    pdf.body(kit.opening)
    mark("opening", start)

    for sheet in kit.sheets:
        who = f"Played by {sheet.played_by}" if sheet.played_by else "Host card"
        start = pdf.page_no() + 1
        pdf.start(f"CHARACTER BOOKLET · {who}")
        pdf.label("CHARACTER BOOKLET")
        pdf.title_line(sheet.role_name, 22)
        pdf.body(who)
        pdf.body(sheet.hook)
        pdf.label("Costume")
        pdf.body(sheet.costume)
        pdf.label("What you want")
        pdf.body(sheet.want)
        pdf.label("Your secret")
        pdf.body(sheet.secret)
        pdf.label("What you know")
        pdf.body(sheet.knows)
        pdf.label("How to play it")
        pdf.body(sheet.delivery)
        if sheet.trait_line:
            pdf.label("Inside joke, as fiction")
            pdf.body(sheet.trait_line)
        pdf.notes()
        mark(f"booklet:{sheet.role_name}", start)

    for packet in kit.packets:
        who = f"Played by {packet.played_by}" if packet.played_by else packet.role_name
        start = pdf.page_no() + 1
        pdf.start(f"CLUE PACKET · {who}")
        pdf.label("PRIVATE CLUE PACKET")
        pdf.title_line(packet.role_name, 18)
        pdf.body(f"{who}. Read only the current round. Do not read ahead.")
        for number, notes in packet.rounds:
            pdf.label(f"Round {number}")
            for note in notes:
                pdf.body(note)
        mark(f"packet:{packet.role_name}", start)

    start = pdf.page_no() + 1
    pdf.start("HOST GUIDE · DO NOT HAND THIS OUT")
    pdf.title_line("Host guide", 20)
    for title, body in kit.host_sections:
        pdf.label(title)
        pdf.body(body)
    mark("host", start)

    start = pdf.page_no() + 1
    pdf.start("SOLUTION · READ AFTER THE VOTE")
    pdf.title_line("The reveal", 20)
    pdf.body(kit.reveal_script)
    mark("solution", start)
    build_pdf.last_marks = marks

    return bytes(pdf.output())
