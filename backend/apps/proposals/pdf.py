"""Proposal PDF rendering using WeasyPrint (with xhtml2pdf fallback if GTK is unavailable)."""

from __future__ import annotations

from io import BytesIO

from django.template.loader import render_to_string


def render_proposal_pdf(proposal) -> bytes:
    """Render a Proposal instance to PDF bytes via WeasyPrint, falling back to xhtml2pdf."""
    html = render_to_string("proposals/proposal_pdf.html", {"proposal": proposal})

    try:
        from weasyprint import HTML

        return HTML(string=html).write_pdf()
    except (ImportError, OSError):
        from xhtml2pdf import pisa

        buffer = BytesIO()
        pisa_status = pisa.CreatePDF(html, dest=buffer)
        if pisa_status.err:
            raise RuntimeError("Failed to generate proposal PDF.") from None
        return buffer.getvalue()
