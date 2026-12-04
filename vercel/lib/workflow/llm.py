"""LLM cover notes for the department emails, built as a LangChain chain.

    prompt (ChatPromptTemplate) | provider (RunnableLambda) | grounding check

Providers
- "kiro" (default): Kiro CLI headless mode, `kiro-cli chat --v2 --no-interactive`, prompt on stdin.
  Authenticates with a stored `kiro-cli login` or the KIRO_API_KEY environment variable.
- "gemini": Gemini API generateContent over HTTPS with the GEMINI_API_KEY (or GOOGLE_API_KEY) environment variable.
  Model from GEMINI_MODEL (default gemini-2.5-flash).
- "none": no LLM, the fixed email template is used.

Choose with HVI_LLM_PROVIDER. Keys are read from the environment only, never stored, logged or put in workflow state.
The LLM only phrases the cover note. Every number in its text must appear in the facts it was given; otherwise the
note is rejected and the template is used. Briefs (tables, scores, costs) always come from code.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

PROVIDERS = ("kiro", "gemini", "none")
MAX_NOTE_CHARS = 1200
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You write the short cover note of an email that sends a heat-vulnerability brief to a city department head. "
     "Write 3 to 5 plain sentences, no greeting, no sign-off, no lists, no markdown. "
     "Use only the facts given. Do not add any number, date or place that is not in the facts. "
     "Say which department the brief is for, the city, how many hexagons it covers and the highest-priority hexagon. "
     "If there are warnings, state them plainly. If sop_actions are given, name the most urgent one for this "
     "department and keep its source id in square brackets, for example [ERC-2021-FA]. "
     "Do not use tools. Reply with the note text only."),
    ("human", "Facts (JSON):\n{facts}"),
])


class ProviderError(RuntimeError):
    pass


# ---------------------------------------------------------------- providers
def _prompt_text(prompt_value):
    return "\n\n".join(m.content for m in prompt_value.to_messages())


class KiroCLIProvider:
    """Runs Kiro CLI headless. No tools are trusted, and it runs in an empty temporary folder so it cannot read
    the project. Uses the stored login, or KIRO_API_KEY from the environment."""

    name = "kiro"

    def __init__(self, executable=None, timeout=90, model=None, runner=subprocess.run):
        self.executable = executable or os.environ.get("KIRO_CLI") or shutil.which("kiro-cli")
        self.timeout = timeout
        self.model = model or os.environ.get("KIRO_MODEL")
        self.runner = runner

    def available(self):
        """True when kiro-cli exists and is authenticated (KIRO_API_KEY set, or `kiro-cli whoami` shows a login)."""
        if not self.executable:
            return False
        if os.environ.get("KIRO_API_KEY"):
            return True
        try:
            proc = self.runner([self.executable, "whoami"], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=20, shell=False)
        except (OSError, subprocess.TimeoutExpired):
            return False
        text = ANSI_RE.sub("", (proc.stdout or "") + (proc.stderr or "")).lower()
        return proc.returncode == 0 and "not logged in" not in text

    def __call__(self, prompt_value):
        if not self.executable:
            raise ProviderError("kiro-cli not found (install Kiro CLI or set KIRO_CLI)")
        args = [self.executable, "chat", "--v2", "--no-interactive"]
        if self.model:
            args += ["--model", self.model]
        env = {k: v for k, v in os.environ.items()}  # KIRO_API_KEY, if set, is inherited, never placed in args
        with tempfile.TemporaryDirectory(prefix="hvi_kiro_") as cwd:
            try:
                proc = self.runner(args, input=_prompt_text(prompt_value), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=self.timeout, cwd=cwd, env=env, shell=False)
            except subprocess.TimeoutExpired:
                raise ProviderError(f"kiro-cli timed out after {self.timeout} s")
            except OSError as exc:
                raise ProviderError(f"kiro-cli could not start: {type(exc).__name__}")
        if proc.returncode != 0:
            first = ANSI_RE.sub("", (proc.stderr or proc.stdout or "")).strip().splitlines()[:1]
            raise ProviderError(f"kiro-cli exit {proc.returncode}: {first[0][:160] if first else 'no output'}")
        return clean_cli_output(proc.stdout)


class GeminiProvider:
    name = "gemini"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, api_key=None, model=None, timeout=30, opener=urllib.request.urlopen):
        self._key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.model = model or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash"
        if not re.fullmatch(r"[A-Za-z0-9.\-]+", self.model):
            raise ValueError("invalid Gemini model name")
        self.timeout, self.opener = timeout, opener

    def available(self):
        return bool(self._key)

    def __call__(self, prompt_value):
        if not self._key:
            raise ProviderError("GEMINI_API_KEY is not set")
        msgs = prompt_value.to_messages()
        system = "\n".join(m.content for m in msgs if m.type == "system")
        user = "\n".join(m.content for m in msgs if m.type != "system")
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1024}}
        req = urllib.request.Request(self.URL.format(model=self.model), data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": self._key}, method="POST")
        try:
            with self.opener(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            raise ProviderError(f"Gemini HTTP {exc.code}")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise ProviderError(f"Gemini request failed: {type(exc).__name__}")
        try:
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts if not p.get("thought"))
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Gemini returned no text")


def clean_cli_output(text):
    """Strip ANSI codes, the CLI's prompt marker and tool/status lines from Kiro CLI plain-text output."""
    lines = []
    for raw in ANSI_RE.sub("", text or "").replace("\r", "").splitlines():
        line = raw.strip()
        if not line or line.startswith(("▸", "●", "⠋", "⠙", "⠹", "Credits:", "Time:", "WARNING", "[")):
            continue
        lines.append(line[2:] if line.startswith("> ") else line)
    return " ".join(lines).strip()


# ---------------------------------------------------------------- grounding check
def _numbers_in(obj, out):
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out.add(_norm(str(obj)))
    elif isinstance(obj, str):
        out.update(_norm(n) for n in NUMBER_RE.findall(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _numbers_in(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _numbers_in(v, out)
    return out


def _norm(n):
    return n.rstrip("0").rstrip(".") if "." in n else n.lstrip("0") or "0"


def check_grounded(note, facts):
    """Return the cleaned note, or raise ProviderError if it is empty, too long or has a number not in the facts."""
    note = re.sub(r"\s+", " ", (note or "")).strip().strip('"')
    if not note:
        raise ProviderError("empty note")
    if len(note) > MAX_NOTE_CHARS:
        raise ProviderError("note too long")
    allowed = _numbers_in(facts, set())
    extra = {_norm(n) for n in NUMBER_RE.findall(note)} - allowed
    if extra:
        raise ProviderError(f"note has numbers not in the facts: {sorted(extra)[:5]}")
    return note


# ---------------------------------------------------------------- writer used by the workflow
class CoverNoteWriter:
    """Callable(facts) -> str. Plugged into workflow.nodes.set_cover_note_writer(). Any failure raises, and the
    workflow then falls back to the fixed template. After `max_failures` provider failures it stops calling the
    provider for the rest of the process (for example when Kiro CLI is not logged in)."""

    def __init__(self, provider, max_failures=2):
        self.provider = provider
        self.chain = PROMPT | RunnableLambda(provider)
        self.max_failures = max_failures
        self.failures = 0
        self.last_error = None
        self.calls = 0
        self._lock = threading.Lock()

    @property
    def name(self):
        return self.provider.name

    def __call__(self, facts):
        with self._lock:
            if self.failures >= self.max_failures:
                raise ProviderError(f"{self.name} disabled after {self.failures} failures: {self.last_error}")
            self.calls += 1
        try:
            text = self.chain.invoke({"facts": json.dumps(facts, ensure_ascii=False, sort_keys=True)})
            return check_grounded(text, facts)
        except Exception as exc:
            with self._lock:
                self.failures += 1
                self.last_error = str(exc)[:200]
            raise


def make_provider(name=None):
    name = (name or os.environ.get("HVI_LLM_PROVIDER") or "kiro").lower()
    if name not in PROVIDERS:
        raise ValueError(f"HVI_LLM_PROVIDER must be one of {PROVIDERS}, not {name!r}")
    if name == "kiro":
        return KiroCLIProvider()
    if name == "gemini":
        return GeminiProvider()
    return None


def make_writer(name=None):
    """Return a CoverNoteWriter for the chosen provider, or None for 'none' or when the provider is not set up."""
    provider = make_provider(name)
    if provider is None or not provider.available():
        return None
    return CoverNoteWriter(provider)


def describe(writer, requested=None):
    requested = (requested or os.environ.get("HVI_LLM_PROVIDER") or "kiro").lower()
    if writer is not None:
        return f"LLM cover notes: {writer.name}"
    if requested == "none":
        return "LLM cover notes: off (template)"
    hint = "install Kiro CLI and run `kiro-cli login` or set KIRO_API_KEY" if requested == "kiro" else "set GEMINI_API_KEY"
    return f"LLM cover notes: {requested} not available ({hint}); using the template"
