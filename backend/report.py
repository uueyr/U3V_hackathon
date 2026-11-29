"""Step 11 · Build PDF: the saved plan. Used by main.py (--pdf) and the web app's "Download PDF".

Contents: when to cut (only if a tree type was chosen) · the plan picture · the original photo and the
mask · one entry per marked branch (why, check, how to cut, who marked it, done or not, sources) ·
the dead-wood tip · the questions asked and their answers. Uses fpdf2.
Output: path of the PDF file
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from fpdf import FPDF
from PIL import Image

from . import parameters as P
from . import texts

# a font with dashes and arrows; the built-in PDF fonts only have basic Latin letters
FONTS = [("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
         ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
         ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf")]
RGB = {"red": (190, 30, 30), "yellow": (165, 115, 0), "green": (30, 120, 60)}


class _Doc(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_auto_page_break(True, margin=15)
        self.set_image_filter("DCTDecode")                       # photos as JPEG: a small file
        found = next((f for f in FONTS if all(Path(p).is_file() for p in f)), None)
        self.family_name, self.unicode = ("plan", True) if found else ("helvetica", False)
        if found:
            self.add_font("plan", "", found[0])
            self.add_font("plan", "B", found[1])

    def clean(self, text: str) -> str:
        """Without emoji and symbols the font can't draw."""
        text = text.replace("⚠️", "!").replace("⚠", "!").replace("✂ ", "")
        text = "".join(c for c in text if ord(c) < 0x2600).strip()
        if not self.unicode:
            for old, new in (("–", "-"), ("—", "-"), ("’", "'"), ("→", "->")):
                text = text.replace(old, new)
            text = text.encode("latin-1", "replace").decode("latin-1")
        return text

    def say(self, text: str, size: float = 10.5, bold: bool = False, colour: tuple = (30, 40, 35),
            before: float = 0.0) -> None:
        if before:
            self.ln(before)
        self.set_font(self.family_name, "B" if bold else "", size)
        self.set_text_color(*colour)
        self.multi_cell(0, size * 0.5, self.clean(text), new_x="LMARGIN", new_y="NEXT")

    def heading(self, text: str) -> None:
        if self.get_y() > self.h - 40:
            self.add_page()
        self.say(text, 13, bold=True, colour=(36, 75, 54), before=4)

    def picture(self, image: Image.Image, x: float, max_w: float, max_h: float) -> float:
        """Draw at the current height, fitted into max_w × max_h; returns the height used."""
        small = image.convert("RGB")
        small.thumbnail((1600, 1600))
        scale = min(max_w / small.width, max_h / small.height)
        w, h = small.width * scale, small.height * scale
        self.image(small, x=x + (max_w - w) / 2, y=self.get_y(), w=w, h=h)
        return h


def build_pdf(image: Image.Image, result: Any, out_dir: Path, chats: list[dict] | None = None,
              done: set[int] | None = None) -> Path:
    """Input:  prepared photo, PlanResult, folder, the questions asked (dicts with branch, question, rule,
               decision, text, label, sources), numbers of the branches ticked as cut
    Output: path of the PDF"""
    pdf = _Doc()
    pdf.add_page()
    season = result.season
    tree = season.tree_type if season.windows else "not specified"
    pdf.say("PruneGuide: your pruning plan", 18, bold=True, colour=(36, 75, 54))
    pdf.say(f"Tree type: {tree}  ·  Made on {date.today():%d %B %Y}")
    for message in result.messages:
        pdf.say(message, before=2, bold=message.startswith("⚠"))

    if season.windows:
        pdf.heading("When to cut")
        for w in season.windows:
            pdf.say(f"{w.months} ({w.season}). {w.notes}", before=1)
            pdf.say(f"Source: {w.source}, p.{w.page}", 8.5, colour=(90, 100, 95))
        pdf.say("Dead, broken or diseased wood can be removed any time.", before=1)

    pdf.heading("What to cut and what to keep")
    pdf.say("Red: cut. Yellow: be careful, check at the tree first. Green: keep. No colour: not checked. Numbers match the branches below.")
    pdf.ln(2)
    if result.plan_image is not None:
        if pdf.h - pdf.b_margin - pdf.get_y() < 110:
            pdf.add_page()
        height = pdf.picture(result.plan_image, pdf.l_margin, pdf.epw, pdf.h - pdf.b_margin - pdf.get_y())
        pdf.set_y(pdf.get_y() + height + 2)

    pdf.add_page()
    pdf.heading("Your photo and what was recognised as the tree")
    pdf.ln(2)
    top, half = pdf.get_y(), (pdf.epw - 6) / 2
    heights = [pdf.picture(image, pdf.l_margin, half, 120)]
    if result.mask is not None:
        painted = np.asarray(image.convert("RGB")).copy()
        painted[result.mask.mask] = (255, 0, 200)
        pdf.set_y(top)
        heights.append(pdf.picture(Image.fromarray(painted), pdf.l_margin + half + 6, half, 120))
    pdf.set_y(top + max(heights) + 2)
    pdf.say("Left: the original photo. Right: pink = the parts the AI recognised as your tree.", 8.5,
            colour=(90, 100, 95))

    pdf.heading("Branches")
    explained = {e.branch_id: e for e in result.explanations or []}
    listed = sorted((d for d in result.decisions or [] if d.branch_id in explained and
                     (d.colour != "green" or d.user_choice)), key=lambda d: (d.colour != "red", d.branch_id))
    if not listed:
        pdf.say("No branch needs cutting or checking.")
    for d in listed:
        e = explained[d.branch_id]
        if pdf.get_y() > pdf.h - 50:
            pdf.add_page()
        planned = texts.COLOUR_LABEL["yellow" if d.yellow_reasons else "red"]
        marked = (f"Marked by you (the plan said: {planned})" if d.user_choice else "Marked by the rules")
        pdf.say(f"Branch {d.branch_id}: {texts.COLOUR_LABEL[d.colour]}", 11.5, bold=True, colour=RGB[d.colour], before=3)
        pdf.say(marked + (f"  ·  Cut done: {'yes' if d.branch_id in (done or set()) else 'not yet'}"
                          if d.colour == "red" else ""), 9, colour=(90, 100, 95))
        pdf.say(e.why)
        if e.check:
            pdf.say(f"Check at the tree: {e.check}")
            pdf.say(f"Yes: {e.if_yes}")
            pdf.say(f"No: {e.if_no}")
        how = e.how or (texts.HOW_TO_CUT if d.colour == "red" else None)
        if how:
            pdf.say(f"How to cut: {how}")
        sources = "; ".join(dict.fromkeys(s.label() for s in e.sources))
        pdf.say(f"{texts.RULE_NAMES[d.rule_id]}. Source: {sources}", 8.5, colour=(90, 100, 95))
    pdf.say("Every other branch drawn in green: keep it.", before=3)
    if result.mask is not None and P.PAINT_UNMARKED_RED:
        pdf.say(texts.THIN_RED_NOTE, before=2)
    pdf.say(texts.DEAD_WOOD_TIP, before=2)


    pdf.heading("Your questions")
    if not chats:
        pdf.say("No questions were asked.")
    for chat in chats or []:
        pdf.say(f"Branch {chat['branch']} ({chat['decision']}, {chat['rule']})", 9, colour=(90, 100, 95), before=3)
        pdf.say(f"You: {chat['question']}", bold=True)
        pdf.say(f"Answer: {chat['text']}")
        pdf.say(chat["label"] + (f" Guides used: {'; '.join(chat['sources'])}" if chat["sources"] else ""), 8.5,
                colour=(90, 100, 95))

    pdf.say("The advice is not checked by a gardener.", 8.5, colour=(90, 100, 95), before=6)
    path = Path(out_dir) / "pruning-plan.pdf"
    pdf.output(str(path))
    return path
