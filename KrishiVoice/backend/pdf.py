import io, os
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
import logic

FONT, SHAPE = "Helvetica", 0
for path in (os.getenv("PDF_FONT", ""), r"C:\Windows\Fonts\Nirmala.ttf", r"C:\Windows\Fonts\Nirmala.ttc"):
    if path and os.path.exists(path):
        pdfmetrics.registerFont(TTFont("Indic", path, shapable=True))
        FONT, SHAPE = "Indic", 1
        break
GREEN = colors.HexColor("#123d2a")
SIGN = {"whole_plot_yellowing": "Yellowing across the whole plot", "sudden_wilting": "Sudden wilting", "pest_swarm": "Pest swarm"}


def style(size=10, color=colors.black):
    return ParagraphStyle("s", fontName=FONT, fontSize=size, leading=size * 1.5, textColor=color, shaping=SHAPE, spaceAfter=4)


def P(text, *a):
    return Paragraph(escape(str(text)), style(*a))


def table(rows):
    t = Table([[P(k, 10, GREEN), P(v or "Not provided")] for k, v in rows], colWidths=[140, 375])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .5, colors.HexColor("#cfdcc4")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef4e8"))]))
    return t


def build(s):
    buf = io.BytesIO()
    head = lambda x: P(x, 13, GREEN)
    warn = ", ".join(SIGN[x] for x in s["signs"])
    body = [P("KrishiVoice | Crop Health Field Report", 18, GREEN),
            table([("Report ID", s["ref"]), ("Submitted", s.get("submitted_at")), ("Farmer", s.get("farmer")), ("Village / block", s.get("location") or "Not provided"), ("Status", logic.status(s))]),
            head("Escalation"),
            P(f"URGENT: {warn}. Contact the local agriculture officer now." if warn else "No escalation sign was flagged.",
              11, colors.HexColor("#b3261e") if warn else colors.black),
            head("Field details"),
            table([(logic.TEXT["en-IN"]["labels"][i], s["report"].get(f)) for i, f in enumerate(logic.FIELDS)]),
            head("Confirmation"), P("Confirmed by the farmer." if s["confirmed"] else "Changed since confirmation. Needs confirming again."),
            head("Conversation transcript")]
    body += [P(f"{m['who']}: {m['text']}", 9) for m in s.get("transcript", [])] or [P("No voice transcript.")]
    body += [head("Activity timeline")] + [P(f"{h['at']}  {h['event']}", 9) for h in s.get("history", [])]
    body += [head("Disclaimer"), P("This records what the farmer reported. It is not a confirmed agricultural diagnosis and gives no treatment advice.", 9)]
    SimpleDocTemplate(buf, title=s["ref"], leftMargin=40, rightMargin=40).build(body)
    return buf.getvalue()
