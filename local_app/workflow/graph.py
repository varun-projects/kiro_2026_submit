"""LangGraph assembly.

 parse_request -> load_and_score -> plan_routing
     -> [prepare_department x N]  (parallel, Send)      build brief, render PDF, compose email
     -> approval_gate                                   optional interrupt, resume with Command
     -> [send_department x N]     (parallel, Send)      deliver -> retry loop -> confirm
     -> summarize -> END
Any invalid step goes straight to summarize, so nothing is written or sent.
"""
import time
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send

from . import nodes
from .mail_client import MailClient
from .state import BriefState, SendState

MAX_RETRIES = 3                      # retries after the first attempt
BACKOFF_SECONDS = (0.5, 1.0, 2.0)


def build_send_graph(client, sleep, backoff, max_retries):
    deliver, route_after_deliver, confirm, finish_failed = nodes.make_send_nodes(client, sleep, backoff, max_retries)
    g = StateGraph(SendState)
    g.add_node("deliver", deliver)
    g.add_node("confirm", confirm)
    g.add_node("finish_failed", finish_failed)
    g.add_edge(START, "deliver")
    g.add_conditional_edges("deliver", route_after_deliver, ["deliver", "confirm", "finish_failed"])
    g.add_edge("confirm", END)
    g.add_edge("finish_failed", END)
    return g.compile()


def build_workflow(client, approval=False, checkpointer=None, sleep=time.sleep, backoff=BACKOFF_SECONDS, max_retries=MAX_RETRIES):
    send_graph = build_send_graph(client, sleep, backoff, max_retries)

    def send_department(payload):
        out = send_graph.invoke({"dept": payload["dept"], "pdf_path": payload["pdf_path"], "message": payload["message"]})
        return {"results": [{"dept": payload["dept"], "status": out["status"], "message_id": out.get("message_id"),
                             "pdf_path": payload["pdf_path"], "attempts": out.get("attempts", 0),
                             "cover_note": payload.get("cover_note", "template"),
                             "to": payload["message"]["to"], "error": out.get("error")}]}

    def route_after_parse(s):
        return "summarize" if s.get("error") else "load_and_score"

    def route_after_score(s):
        return "summarize" if s.get("error") else "plan_routing"

    def route_after_plan(s):
        if not s.get("recipients"):
            return "summarize"
        return [Send("prepare_department", {"dept": d, "params": s["params"], "rows": s["rows"], "ctx": s["ctx"]})
                for d in s["recipients"]]

    def route_after_approval(s):
        prepared = s.get("prepared", [])
        if not prepared:
            return "summarize"
        if not s.get("approved"):
            return "reject_all"
        return [Send("send_department", {"dept": p["dept"], "pdf_path": p["pdf_path"], "message": p["message"],
                                         "cover_note": p.get("cover_note", "template")}) for p in prepared]

    g = StateGraph(BriefState)
    g.add_node("parse_request", nodes.parse_request)
    g.add_node("load_and_score", nodes.load_and_score)
    g.add_node("plan_routing", nodes.plan_routing)
    g.add_node("prepare_department", nodes.prepare_department)
    g.add_node("approval_gate", nodes.make_approval_gate(approval))
    g.add_node("send_department", send_department)
    g.add_node("reject_all", nodes.reject_all)
    g.add_node("summarize", nodes.summarize)
    g.add_edge(START, "parse_request")
    g.add_conditional_edges("parse_request", route_after_parse, ["load_and_score", "summarize"])
    g.add_conditional_edges("load_and_score", route_after_score, ["plan_routing", "summarize"])
    g.add_conditional_edges("plan_routing", route_after_plan, ["prepare_department", "summarize"])
    g.add_edge("prepare_department", "approval_gate")
    g.add_conditional_edges("approval_gate", route_after_approval, ["send_department", "reject_all", "summarize"])
    g.add_edge("send_department", "summarize")
    g.add_edge("reject_all", "summarize")
    g.add_edge("summarize", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())


class Workflow:
    """Convenience wrapper: run(), and resume() after an approval pause."""

    def __init__(self, client=None, approval=False, checkpointer=None, **kwargs):
        self.client = client or MailClient()
        self.approval = approval
        self.graph = build_workflow(self.client, approval=approval, checkpointer=checkpointer, **kwargs)

    def run(self, request, thread_id=None):
        thread_id = thread_id or uuid.uuid4().hex
        out = self.graph.invoke({"request": request}, self._config(thread_id))
        return self._package(out, thread_id)

    def resume(self, thread_id, approve):
        out = self.graph.invoke(Command(resume=bool(approve)), self._config(thread_id))
        return self._package(out, thread_id)

    @staticmethod
    def _config(thread_id):
        return {"configurable": {"thread_id": thread_id}}

    def _package(self, out, thread_id):
        pending = out.get("__interrupt__")
        if pending:
            return {"status": "waiting_for_approval", "thread_id": thread_id, "approval_request": pending[0].value}
        results = sorted(out.get("results", []), key=lambda r: r["dept"])
        params = out.get("params") or {}
        return {"status": "error" if out.get("error") else "done", "thread_id": thread_id, "error": out.get("error"),
                "warnings": out.get("warnings", []), "summary": out.get("summary", ""), "results": results,
                "weights_pct": (out.get("ctx") or {}).get("weights"), "city": params.get("city"), "res": params.get("res")}
