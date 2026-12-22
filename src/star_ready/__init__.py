"""star-ready: make any GitHub repo star-ready in 60 seconds."""

from .audit import AuditReport, CheckResult, audit_repo, grade_for

__version__ = "0.1.0"
__all__ = ["AuditReport", "CheckResult", "audit_repo", "grade_for", "__version__"]
