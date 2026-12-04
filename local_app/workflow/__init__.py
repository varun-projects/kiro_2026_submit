"""LangGraph workflow: PDF briefs per city department, delivered through the mock mail API.

    from workflow import Workflow
    wf = Workflow()                               # needs the mail API running (python mail_api/server.py)
    out = wf.run({"text": "heatwave brief for Paris res 8, top 10, to fire and medical"})
"""
from .graph import Workflow, build_workflow  # noqa: F401
from .mail_client import MailClient  # noqa: F401
