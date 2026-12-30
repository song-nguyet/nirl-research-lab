"""Report generator: Markdown/HTML/JSON + minimal pure-Python PDF (V2)."""
from .generator import (SECTIONS, overall_report, repo_report, report_dict,
                        report_html, report_json, report_pdf_bytes,
                        write_reports)

__all__ = ["SECTIONS", "overall_report", "repo_report", "report_dict",
           "report_html", "report_json", "report_pdf_bytes", "write_reports"]
