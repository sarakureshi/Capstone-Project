import io

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


def build(cert, hackathon, label, verify_url):
    """Return a one-page certificate PDF (Latin characters only, built-in fonts)."""
    out = io.BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(out, pagesize=(width, height))
    c.setTitle(f"Certificate {cert['code']}")
    navy, accent, grey = HexColor("#14183a"), HexColor("#5b4be1"), HexColor("#5d6178")
    c.setStrokeColor(navy)
    c.setLineWidth(3)
    c.rect(24, 24, width - 48, height - 48)
    c.setStrokeColor(accent)
    c.setLineWidth(1)
    c.rect(34, 34, width - 68, height - 68)

    def line(text, y, size, font="Helvetica", colour=navy):
        while size > 8 and stringWidth(text, font, size) > width - 120:
            size -= 1
        c.setFont(font, size)
        c.setFillColor(colour)
        c.drawCentredString(width / 2, y, text)

    line("HACKVERSE", height - 90, 18, "Helvetica-Bold", accent)
    title = "Certificate of Participation" if cert["position"] > 3 else "Certificate of Achievement"
    line(title, height - 145, 34, "Times-Bold")
    line("This is proudly presented to", height - 195, 13, colour=grey)
    line(cert["recipient"], height - 245, 34, "Times-Italic", accent)
    line(f"of team {cert['team_name']} ({cert['group_no']})", height - 280, 13, colour=grey)
    if cert["position"] > 3:
        line("for participating in", height - 315, 13)
    else:
        line(f"for securing the position of {label} in", height - 315, 13)
    line(hackathon["title"], height - 350, 22, "Helvetica-Bold")
    line(f"Final score: {cert['score']:.2f} / 100", height - 380, 12, colour=grey)
    line(f"Organiser: {hackathon['organizer_name']}    |    Issued: {cert['issued_at'][:10]}", 90, 11)
    line(f"Certificate ID: {cert['code']}    Verify at: {verify_url}", 62, 9, colour=grey)
    c.showPage()
    c.save()
    return out.getvalue()
