"""Creates a few sample company PDFs, one folder per role.
Run once:  python -m scripts.make_sample_pdfs"""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

# "folder/file name": (title, [paragraphs])
DOCS = {
    "all/leave_policy.pdf": (
        "Leave Policy",
        [
            "Every employee gets 18 paid leaves per calendar year, plus 10 public holidays declared by the company in January. Leave requests must be submitted in the HR portal at least 3 working days in advance, except for medical emergencies.",
            "Unused paid leaves up to 10 days carry over to the next calendar year. Anything above 10 days lapses on 31 December.",
            "Sick leave is separate: 8 days per year. A medical certificate is required if you are absent for more than 2 consecutive days.",
        ],
    ),
    "all/vpn_setup.pdf": (
        "VPN Setup Guide",
        [
            "Install the company VPN client from the IT portal. Sign in with your work email and approve the multi-factor authentication prompt on your phone.",
            "If the connection fails, restart the client and check that your laptop is listed as a managed device. VPN sessions disconnect automatically after 10 hours.",
            "For persistent issues, raise a ticket with the IT helpdesk at helpdesk@acme.example.",
        ],
    ),
    "hr/salary_bands.pdf": (
        "Salary Bands (Confidential, HR only)",
        [
            "Band L1 covers 6 to 10 LPA. Band L2 covers 10 to 18 LPA. Band L3 covers 18 to 30 LPA. Band L4 covers 30 to 50 LPA.",
            "Salary revisions happen once a year in April. Any move between bands needs approval from the HR director.",
        ],
    ),
    "it/incident_runbook.pdf": (
        "Production Incident Runbook (IT only)",
        [
            "Acknowledge every alert in the on-call tool within 5 minutes. Open a dedicated incident channel and assign an incident commander.",
            "For a Sev1 incident (full outage), post a status update every 30 minutes. If the problem started after a release, roll back the latest deployment first.",
            "A post-incident review must be written within 3 working days of resolution.",
        ],
    ),
    "finance/budget_approval_matrix.pdf": (
        "Budget Approval Matrix (Finance only)",
        [
            "Purchases up to Rs. 50000 are approved by the line manager. From Rs. 50000 up to Rs. 5 lakh the department head approves.",
            "From Rs. 5 lakh up to Rs. 25 lakh the VP Finance approves. Anything above Rs. 25 lakh needs CFO approval.",
        ],
    ),
}


def write_pdf(path: Path, title: str, paragraphs: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, title)
    y -= 35
    c.setFont("Helvetica", 11)
    for paragraph in paragraphs:
        for line in simpleSplit(paragraph, "Helvetica", 11, width - 100):
            c.drawString(50, y, line)
            y -= 16
        y -= 10
    c.save()


if __name__ == "__main__":
    for relative, (title, paragraphs) in DOCS.items():
        write_pdf(Path("data/docs") / relative, title, paragraphs)
        print("created", relative)
