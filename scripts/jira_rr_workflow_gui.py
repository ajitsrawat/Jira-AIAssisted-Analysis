#!/usr/bin/env python3
"""
R&R Jira Workflow GUI

Requirements covered:
1) Two tabs with clickable Jira lists (25.7 MP2 and 26.7).
2) Clicking a Jira opens a new workflow tab in the same GUI.
3) Assignee dropdown based on R&R team dataset.
4) Separate editable comment pane.
5) Multi-select suggested components with add/replace mode.
6) Status change dropdown with only valid Jira transitions.
"""

import os
import sys
import webbrowser
import json
import re
import threading
import gzip
import zipfile
import tarfile
from datetime import datetime, timezone, timedelta
import tkinter as tk
from tkinter import ttk, messagebox

try:
    from jira import JIRA
except ImportError:
    print("Install dependency: pip install jira", file=sys.stderr)
    sys.exit(1)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

try:
    from jira_query_script import get_credentials
    from rr_jira_users import USERS, resolve_assignee_from_fields
    from rr_components import RR_COMPONENTS, is_in_rr_components
except Exception as exc:
    print(f"Import error: {exc}", file=sys.stderr)
    sys.exit(1)

JIRA_SERVER = os.environ.get("JIRA_SERVER", "https://jiradc2.ext.net.nokia.com/").rstrip("/")
JQL_257_MP2 = "filter = 663366 ORDER BY updated DESC"
JQL_267 = "filter = 663367 ORDER BY updated DESC"

def _component_hint_abspath(hint: str) -> str:
    """Resolve a component scan root under REPO_ROOT. Supports nested hints, e.g. ims_common/kpp."""
    parts = [p for p in hint.replace("\\", "/").split("/") if p]
    return os.path.join(REPO_ROOT, *parts)


# Jira component name -> repo subtrees to scan (relpath segments under REPO_ROOT).
# Use "ims_common/kpp" not a lone "kpp" — top-level kpp/ usually does not exist.
COMPONENT_PATH_HINTS = {
    "CFX - ICM Tools": ["ims_common", "icm", "tools"],
    "KPP": ["ims_common/kpp", "ims_common"],
    "Kafka": ["ims_common", "kafkaProducer", "kpp"],
    "KFKP": ["ims_common", "kpp", "kafka"],
    "CFX - IPSec-Dispatcher": ["ims_common", "ipsec"],
    "CFX - CSCF IP-Dispatcher": ["ims_common", "dispatcher"],
}

CODE_EXTENSIONS = {".c", ".cc", ".cpp", ".h", ".hpp", ".py", ".pl", ".sh", ".yaml", ".yml", ".xml", ".ini", ".conf"}

# Down-weight very common tokens so per-issue matches (from description/attachments) rank higher.
_CODE_KEYWORD_GENERIC = frozenset(
    {
        "assignee", "component", "components", "configuration", "default", "system", "create",
        "validation", "transition", "setting", "running", "unknown", "warning", "failed", "alarm",
        "period", "property", "filter", "logging", "initialized", "statistics", "variables",
        "variable", "environmental", "mechanism", "rotation", "records", "sanitize",
    }
)
DATA_FLAG_NO_TRACTION_DAYS = int(os.environ.get("DATA_FLAG_NO_TRACTION_DAYS", "14"))
DATA_FLAG_STALE_UPDATED_DAYS = int(os.environ.get("DATA_FLAG_STALE_UPDATED_DAYS", "7"))
BACKLOG_STATUS_NAMES = {"backlog"}
# Due date + assignee policy: these statuses allow a non-R&R assignee without policy warning.
DUE_DATE_ALLOWED_STATUSES = {"ready for verification", "closed", "waiting for build", "in verification"}
ASSIGNEE_COMBO_PLACEHOLDER = "-- Select R&R assignee to apply --"
ANALYSIS_OUTPUT_SUBDIR = "AI analysis and Results"


def status_allows_non_rr_assignee(status_name: str) -> bool:
    """True when external (non-R&R) assignee is allowed without ACTION REQUIRED policy."""
    return str(status_name or "").strip().lower() in DUE_DATE_ALLOWED_STATUSES

def safe_text(value, limit=160):
    if value is None:
        return ""
    text = str(value).replace("\n", " ").strip()
    return text[:limit]


def jira_user_display_name(user_obj, unassigned="(unassigned)"):
    """
    Human-readable name for a Jira user/assignee resource.
    displayName is often set but may be None (REST still returns the user); fall back to
    name, emailAddress, or key so UI never shows a blank assignee when one exists.
    """
    if user_obj is None:
        return unassigned
    dn = getattr(user_obj, "displayName", None)
    if dn is not None and str(dn).strip():
        return str(dn).strip()
    for attr in ("name", "emailAddress", "key"):
        v = getattr(user_obj, attr, None)
        if v is not None and str(v).strip():
            return str(v).strip()
    return unassigned


def parse_jira_datetime(value):
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    # Jira timestamps may include timezone as +0000; convert to ISO-compatible +00:00.
    text = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", text)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_jira_date(value):
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        dt = datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc)


def sanitize_technical_comment(comment_text):
    """
    Remove internal decision-policy wording from user-facing comment drafts.
    Keep only technical conclusions and actionable guidance.
    """
    text = str(comment_text or "").strip()
    if not text:
        return ""

    # Remove workflow/policy/internal-classification statements.
    patterns = [
        r"(?i)\bthe attachments list multiple cves/ghsas[^.]*\.\s*",
        r"(?i)\bbased on cve handling policy[^.]*\.\s*",
        r"(?i)\bthis remains a security-cve case[^.]*\.\s*",
        r"(?i)\bsecurity reserved for cve/eol[^.]*\.\s*",
        r"(?i)\bper policy[^.]*\.\s*",
        r"(?i)\bper current policy[^.]*\.\s*",
        r"(?i)\(policy:\s*security only for cve/eol\)\.?\s*",
    ]
    for pattern in patterns:
        text = re.sub(pattern, "", text)

    # Normalize whitespace after removals.
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text


COMPONENT_ALIAS_MAP = {
    "envoy/vtap": ["Envoy", "CFX-vtap-edgeProxy"],
    "envoy": ["Envoy"],
    "vtap": ["CFX-vtap-edgeProxy"],
    "edgeproxy": ["CFX-vtap-edgeProxy"],
    "cfx-vtap-edgeproxy": ["CFX-vtap-edgeProxy"],
}


def normalize_suggested_components(raw_components):
    """
    Convert shorthand/free-text component suggestions into canonical Jira component names.
    Unknown values are skipped to avoid invalid suggestions in GUI/apply flow.
    """
    if not isinstance(raw_components, list):
        return []
    canonical_map = {name.lower(): name for name in RR_COMPONENTS}
    result = []
    seen = set()

    def _add(name):
        key = str(name or "").strip().lower()
        if not key:
            return
        if key in canonical_map:
            value = canonical_map[key]
            if value not in seen:
                seen.add(value)
                result.append(value)
            return
        aliases = COMPONENT_ALIAS_MAP.get(key, [])
        for alias in aliases:
            alias_key = alias.lower()
            if alias_key in canonical_map:
                value = canonical_map[alias_key]
                if value not in seen:
                    seen.add(value)
                    result.append(value)

    for item in raw_components:
        text = str(item or "").strip()
        if not text:
            continue
        lowered = text.lower()
        if lowered in COMPONENT_ALIAS_MAP:
            for alias in COMPONENT_ALIAS_MAP[lowered]:
                _add(alias)
            continue
        # Handle common shorthand separators (e.g. "Envoy/Vtap").
        if "/" in text:
            for part in text.split("/"):
                _add(part)
            continue
        _add(text)
    return result


def infer_security_subtype_from_text(*parts):
    merged = " ".join((p or "") for p in parts).lower()
    if re.search(r"\bcve[-\s:]?\d{4}-\d+\b", merged) or re.search(r"\bcve\b", merged):
        return "cve"
    if re.search(r"\beol\b", merged) or "end of life" in merged:
        return "eol"
    return "other"


def apply_security_cve_workflow_rules(payload):
    """
    Enforce consistent workflow behavior for security CVE Jira handling.
    """
    if not isinstance(payload, dict):
        return payload
    data_analysis = payload.get("data_analysis", {}) if isinstance(payload.get("data_analysis"), dict) else {}
    technical_analysis = payload.get("technical_analysis", {}) if isinstance(payload.get("technical_analysis"), dict) else {}
    apply_updates = data_analysis.get("apply_updates", {}) if isinstance(data_analysis.get("apply_updates"), dict) else {}
    security_reco = technical_analysis.get("security_recommendations", {}) if isinstance(technical_analysis.get("security_recommendations"), dict) else {}

    category = str(technical_analysis.get("category", "") or "").strip().lower()
    subtype = str(technical_analysis.get("security_subtype", "") or "").strip().lower()
    if category != "security" or subtype != "cve":
        return payload

    data_analysis["suggested_components"] = normalize_suggested_components(list(data_analysis.get("suggested_components", []) or []))
    route_to_platform = bool(security_reco.get("route_to_platform_team", False))
    recommend_component_change = bool(security_reco.get("recommend_component_change", False))

    if route_to_platform:
        # CVE cases routed to platform should explicitly stage assignee update in GUI.
        apply_updates["update_assignee"] = True
        if not str(data_analysis.get("assignee", "") or "").strip():
            data_analysis["assignee"] = "Platform Team"
        security_reco["keep_assignee_unchanged"] = False
    if recommend_component_change:
        # Component recommendation should explicitly stage component update in GUI.
        if data_analysis.get("suggested_components"):
            apply_updates["update_suggested_components"] = True

    if route_to_platform and recommend_component_change:
        comment = str(technical_analysis.get("comment", "") or "").strip()
        if comment and "Recommended actions:" not in comment:
            technical_analysis["comment"] = (
                "Recommended actions: (1) update component to the impacted CVE-owning component, "
                "and (2) route ownership to Platform Team. "
                + comment
            )

    data_analysis["apply_updates"] = apply_updates
    technical_analysis["security_recommendations"] = security_reco
    payload["data_analysis"] = data_analysis
    payload["technical_analysis"] = technical_analysis
    return payload


def infer_category_from_text(*parts):
    merged = " ".join((p or "") for p in parts).lower()
    # Security category is intentionally strict:
    # classify as security only for CVE or EOL.
    # Scan-origin issues are treated as functional by policy.
    if re.search(r"\bcve[-\s:]?\d{4}-\d+\b", merged) or re.search(r"\bcve\b", merged):
        return "security"
    if re.search(r"\beol\b", merged) or "end of life" in merged:
        return "security"
    return "functional"


def normalize_analysis_payload(raw_data, issue_summary="", issue_description=""):
    """
    Normalize both old and new AI result formats to a unified payload model.
    """
    if not isinstance(raw_data, dict):
        raw_data = {}

    # New format already present.
    if isinstance(raw_data.get("data_analysis"), dict) and isinstance(raw_data.get("technical_analysis"), dict):
        technical = dict(raw_data["technical_analysis"])
        technical["comment"] = sanitize_technical_comment(technical.get("comment", ""))
        normalized_components = normalize_suggested_components(list(raw_data["data_analysis"].get("suggested_components", []) or []))
        payload = {
            "data_analysis": {
                "assignee": raw_data["data_analysis"].get("assignee"),
                "state": raw_data["data_analysis"].get("state"),
                "suggested_components": normalized_components,
                "apply_updates": {
                    "update_assignee": bool(raw_data["data_analysis"].get("apply_updates", {}).get("update_assignee", False)),
                    "update_state": bool(raw_data["data_analysis"].get("apply_updates", {}).get("update_state", False)),
                    "update_suggested_components": bool(raw_data["data_analysis"].get("apply_updates", {}).get("update_suggested_components", False)),
                },
            },
            "technical_analysis": technical,
            "current_vs_proposed_changes": dict(raw_data.get("current_vs_proposed_changes", {})),
        }
        payload["technical_analysis"].setdefault("code_path_proof", [])
        return apply_security_cve_workflow_rules(payload)

    # Backward compatibility for old format.
    validity = str(raw_data.get("validity", "inconclusive") or "inconclusive").strip().lower()
    if validity in ("confirmed", "likely"):
        verdict = "issue_confirmed"
        evidence_availability = "partially_available" if validity == "likely" else "fully_available"
    elif validity == "not_reproducible":
        verdict = "not_an_issue"
        evidence_availability = "partially_available"
    else:
        verdict = "inconclusive"
        evidence_availability = "partially_available"

    comment_draft = sanitize_technical_comment(raw_data.get("comment_draft", ""))
    category = infer_category_from_text(issue_summary, issue_description, comment_draft, " ".join(raw_data.get("evidence", []) or []))

    payload = {
        "data_analysis": {
            "assignee": str(raw_data.get("suggested_assignee", "") or "").strip() or None,
            "state": str(raw_data.get("proposed_transition", "") or "").strip() or None,
            "suggested_components": normalize_suggested_components(list(raw_data.get("suggested_components", []) or [])),
            "apply_updates": {
                "update_assignee": False,
                "update_state": False,
                "update_suggested_components": False,
            },
        },
        "technical_analysis": {
            "category": category,
            "security_subtype": infer_security_subtype_from_text(issue_summary, issue_description, comment_draft) if category == "security" else None,
            "evidence_availability": evidence_availability,
            "affected_components": [],
            "verdict": verdict,
            "comment": comment_draft,
            "proposes_code_change": False,
            "recommend_assign_back_to_reporter": False,
            "recommended_state": None,
            "security_recommendations": {
                "keep_assignee_unchanged": False,
                "route_to_platform_team": False,
                "recommend_component_change": False,
                "eol_route_team": None,
            },
            "evidence": list(raw_data.get("evidence", []) or []),
            "code_path_proof": list(raw_data.get("code_path_proof", []) or []),
        },
        "current_vs_proposed_changes": {
            "current_code": "",
            "proposed_code": "",
        },
    }
    return apply_security_cve_workflow_rules(payload)


def build_recommended_action_lines(technical_analysis, data_analysis):
    """
    Build bullet lines for Section 5 from structured payload (AI or manual review).
    """
    ta = technical_analysis if isinstance(technical_analysis, dict) else {}
    da = data_analysis if isinstance(data_analysis, dict) else {}
    lines = []
    sr = ta.get("security_recommendations") if isinstance(ta.get("security_recommendations"), dict) else {}
    if sr.get("route_to_platform_team"):
        lines.append("Coordinate with Platform team where dependency/runtime fixes are required.")
    if sr.get("recommend_component_change"):
        lines.append("Update Jira component(s) per technical analysis.")
    eol_team = sr.get("eol_route_team")
    if eol_team:
        lines.append(f"EOL / vendor follow-up: {eol_team}.")
    apply_updates = da.get("apply_updates") if isinstance(da.get("apply_updates"), dict) else {}
    if apply_updates.get("update_assignee") and str(da.get("assignee") or "").strip():
        lines.append(f"Apply assignee: {da.get('assignee')}.")
    if apply_updates.get("update_state") and str(da.get("state") or "").strip():
        lines.append(f"Apply transition to: {da.get('state')}.")
    if apply_updates.get("update_suggested_components") and da.get("suggested_components"):
        comps = ", ".join(str(c) for c in (da.get("suggested_components") or []) if str(c).strip())
        if comps:
            lines.append(f"Apply suggested component(s): {comps}.")
    if ta.get("recommend_assign_back_to_reporter"):
        rs = str(ta.get("recommended_state") or "").strip()
        if rs:
            lines.append(f"Assign back to reporter; consider status: {rs}.")
        else:
            lines.append("Assign back to reporter for missing information (e.g. Wait For Information).")
    elif str(ta.get("recommended_state") or "").strip():
        lines.append(f"Consider status: {ta.get('recommended_state')}.")
    if not lines:
        return ["None specified."]
    return lines


def paragraphize_jira_comment_body(text: str) -> str:
    """
    Split long technical-analysis text into paragraphs so the Jira comment pane
    is not one dense block (blank line between sentences / sentence groups).
    """
    text = str(text or "").strip()
    if not text:
        return "Analysis pending."
    if len(text) <= 200:
        return text
    parts = re.split(r"(?<=[.!?])\s+", text)
    parts = [p.strip() for p in parts if p.strip()]
    if len(parts) <= 1:
        return text
    return "\n\n".join(parts)


def format_jira_comment_sections(
    log_availability,
    assign_back_to_reporter,
    issue_agreed,
    technical_analysis_body,
    recommended_action_lines=None,
):
    log_text = str(log_availability or "partially_available").strip()
    assign_text = "Yes" if bool(assign_back_to_reporter) else "No"
    agreed_text = str(issue_agreed or "Inconclusive").strip()
    technical_text = str(technical_analysis_body or "").strip()
    if not technical_text:
        technical_text = "Analysis pending."
    body_section_4 = paragraphize_jira_comment_body(technical_text)
    if recommended_action_lines is None:
        rec_lines = ["None specified."]
    elif isinstance(recommended_action_lines, (list, tuple)):
        rec_lines = [str(x).strip() for x in recommended_action_lines if str(x).strip()]
        if not rec_lines:
            rec_lines = ["None specified."]
    else:
        rec_lines = [line.strip() for line in str(recommended_action_lines).splitlines() if line.strip()]
        if not rec_lines:
            rec_lines = ["None specified."]
    rec_block = "\n".join(f"- {line}" for line in rec_lines)
    # Blank line after each section title; blank line between sections; Section 4 body is paragraphized.
    return (
        "Section 1: Logs availability\n\n"
        f"- {log_text}\n\n"
        "Section 2: Assign back to reporter\n\n"
        f"- {assign_text}\n\n"
        "Section 3: Reported issue agreed\n\n"
        f"- {agreed_text}\n\n"
        "Section 4: Technical analysis (Description, logs, code)\n\n"
        f"{body_section_4}\n\n"
        "Section 5: Recommended actions\n\n"
        f"{rec_block}\n"
    )


def ensure_credentials_path():
    """
    If JIRA_USER/JIRA_TOKEN are not set, try to locate JiraAccess.txt and
    set JIRA_CREDENTIALS_FILE so jira_query_script.get_credentials() can use it.
    """
    if os.environ.get("JIRA_USER") and os.environ.get("JIRA_TOKEN"):
        return
    if os.environ.get("JIRA_CREDENTIALS_FILE") and os.path.isfile(os.environ["JIRA_CREDENTIALS_FILE"]):
        return

    candidates = [
        os.path.join(REPO_ROOT, "JiraAccess.txt"),
        os.path.join(SCRIPT_DIR, "JiraAccess.txt"),
        os.path.join(os.getcwd(), "JiraAccess.txt"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            os.environ["JIRA_CREDENTIALS_FILE"] = path
            return


class RRWorkflowGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("R&R Jira Workflow")
        self.root.geometry("1400x850")
        self.root.minsize(1100, 700)

        self.jira = None
        self.status_var = tk.StringVar(value="Connecting to Jira...")
        self.issue_tabs = {}
        self.issue_tab_seq = 0
        self.ai_result_index = {}
        self.bulk_job_running = False
        self.bulk_action_buttons = []
        self.bulk_progress_total = 1
        self._jira_lock = threading.Lock()
        self._issue_tab_loading = set()
        self._pending_load_by_frame = {}

        self._build_shell()
        self._connect_and_load()

    def _build_shell(self):
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill=tk.X)
        ttk.Label(top, textvariable=self.status_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.bulk_progress_bar = ttk.Progressbar(
            top,
            mode="determinate",
            length=320,
            maximum=100,
        )
        # Shown only during bulk bundle / bulk AI load operations.

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.notebook.bind("<Button-1>", self._on_notebook_click, add="+")

        self.frame_257 = ttk.Frame(self.notebook, padding=6)
        self.frame_267 = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.frame_257, text="25.7 MP2 Jiras")
        self.notebook.add(self.frame_267, text="26.7 Jiras")

        self.tree_257 = self._build_issue_list_tree(self.frame_257, row_offset=1)
        self.tree_267 = self._build_issue_list_tree(self.frame_267, row_offset=1)
        self._build_release_actions(self.frame_257, self.tree_257, "25.7 MP2")
        self._build_release_actions(self.frame_267, self.tree_267, "26.7")

    def _show_bulk_progress_ui(self, total):
        self.bulk_progress_total = max(int(total), 1)
        self.bulk_progress_bar["maximum"] = self.bulk_progress_total
        self.bulk_progress_bar["value"] = 0
        self.bulk_progress_bar.pack(side=tk.RIGHT, padx=(12, 0))
        self.root.update_idletasks()

    def _hide_bulk_progress_ui(self):
        self.bulk_progress_bar.pack_forget()
        self.bulk_progress_bar["value"] = 0
        self.root.update_idletasks()

    def _bulk_progress_tick(self, idx, total, issue_key, release_label, verb):
        """Run on main thread via root.after — updates status + determinate bar (item idx of total)."""
        total = max(int(total), 1)
        idx = min(max(int(idx), 1), total)
        self.bulk_progress_bar["maximum"] = total
        self.bulk_progress_bar["value"] = idx - 1
        self.status_var.set(f"{release_label}: {verb} {idx}/{total} — {issue_key}")
        self.root.update_idletasks()

    def _bulk_progress_complete(self, total):
        total = max(int(total), 1)
        self.bulk_progress_bar["maximum"] = total
        self.bulk_progress_bar["value"] = total
        self.root.update_idletasks()

    def _build_release_actions(self, parent, tree, release_label):
        row = ttk.Frame(parent, padding=(0, 0, 0, 6))
        row.grid(row=0, column=0, columnspan=2, sticky="ew")
        row.columnconfigure(4, weight=1)
        ttk.Label(row, text=f"{release_label} bulk actions:").grid(row=0, column=0, sticky="w")
        btn_bundle = ttk.Button(
            row,
            text="Generate Bundles (All in list)",
            command=lambda t=tree, r=release_label: self._start_bulk_bundle_generation(t, r),
        )
        btn_bundle.grid(row=0, column=1, sticky="w", padx=(8, 0))
        btn_force_bundle = ttk.Button(
            row,
            text="Force Regenerate Bundles (All)",
            command=lambda t=tree, r=release_label: self._start_bulk_bundle_generation(t, r, force=True),
        )
        btn_force_bundle.grid(row=0, column=2, sticky="w", padx=(8, 0))
        btn_load = ttk.Button(
            row,
            text="Load All AI Results (List only)",
            command=lambda t=tree, r=release_label: self._start_bulk_ai_load(t, r),
        )
        btn_load.grid(row=0, column=3, sticky="w", padx=(8, 0))
        self.bulk_action_buttons.extend([btn_bundle, btn_force_bundle, btn_load])

    def _build_issue_list_tree(self, parent, row_offset=0):
        columns = ("key", "status", "summary", "assignee", "components", "updated", "ai")
        tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
        tree.heading("key", text="Key (double-click)")
        tree.heading("status", text="Status")
        tree.heading("summary", text="Summary")
        tree.heading("assignee", text="Assignee")
        tree.heading("components", text="Components")
        tree.heading("updated", text="Updated")
        tree.heading("ai", text="AI Result")
        tree.column("key", width=140, anchor=tk.W)
        tree.column("status", width=180, anchor=tk.W)
        tree.column("summary", width=430, anchor=tk.W)
        tree.column("assignee", width=220, anchor=tk.W)
        tree.column("components", width=260, anchor=tk.W)
        tree.column("updated", width=110, anchor=tk.W)
        tree.column("ai", width=120, anchor=tk.W)

        ysb = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=tree.yview)
        xsb = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        tree.grid(row=row_offset, column=0, sticky="nsew")
        ysb.grid(row=row_offset, column=1, sticky="ns")
        xsb.grid(row=row_offset + 1, column=0, sticky="ew")
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(row_offset, weight=1)

        tree.bind("<Double-1>", self._open_issue_from_tree)
        return tree

    def _connect_and_load(self):
        try:
            ensure_credentials_path()
            _, token = get_credentials()
            self.jira = JIRA(server=JIRA_SERVER + "/", token_auth=token)
        except Exception as exc:
            messagebox.showerror("Connection Error", f"Failed to connect Jira: {exc}")
            self.status_var.set("Jira connection failed.")
            return

        self.status_var.set("Connected. Loading release tabs...")
        self._load_release_tree(self.tree_257, JQL_257_MP2)
        self._load_release_tree(self.tree_267, JQL_267)
        self.status_var.set("Ready.")

    def _load_release_tree(self, tree, jql):
        tree.delete(*tree.get_children())
        try:
            issues = self.jira.search_issues(jql, maxResults=500, fields="summary,status,assignee,components,updated")
        except Exception as exc:
            messagebox.showerror("JQL Error", f"Failed query:\n{jql}\n\n{exc}")
            return

        file_index = self._build_analysis_file_index()
        for issue in issues:
            assignee = jira_user_display_name(issue.fields.assignee)
            comps = ", ".join(c.name for c in (issue.fields.components or [])) or "(none)"
            updated = issue.fields.updated[:10] if issue.fields.updated else ""
            ai_status = self._quick_ai_status(issue.key, file_index=file_index)
            tree.insert(
                "",
                tk.END,
                values=(
                    issue.key,
                    safe_text(getattr(issue.fields.status, "name", "")),
                    safe_text(issue.fields.summary, 220),
                    safe_text(assignee, 90),
                    safe_text(comps, 140),
                    updated,
                    ai_status,
                ),
            )

    def _build_analysis_file_index(self):
        ai_mtimes = {}
        bundle_mtimes = {}
        dirs = [
            self._analysis_output_dir(),
            os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated")),
        ]
        for folder in dirs:
            if not os.path.isdir(folder):
                continue
            try:
                names = os.listdir(folder)
            except Exception:
                continue
            for name in names:
                lower = name.lower()
                full = os.path.join(folder, name)
                try:
                    mt = os.path.getmtime(full)
                except OSError:
                    continue
                if lower.endswith("_ai_result.json"):
                    key = name[:-len("_ai_result.json")]
                    ai_mtimes.setdefault(key, mt)
                elif lower.endswith("_analysis_bundle.json"):
                    key = name[:-len("_analysis_bundle.json")]
                    bundle_mtimes.setdefault(key, mt)
        return {"ai_mtimes": ai_mtimes, "bundle_mtimes": bundle_mtimes}

    def _quick_ai_status(self, issue_key, file_index=None):
        if file_index:
            ai_mt = file_index.get("ai_mtimes", {}).get(issue_key)
            bundle_mt = file_index.get("bundle_mtimes", {}).get(issue_key)
            if ai_mt is None:
                return "missing"
            if bundle_mt is not None and ai_mt < bundle_mt:
                return "stale"
            return "found"

        path = self._resolve_ai_result_path(issue_key)
        if not path:
            return "missing"
        if self._is_ai_result_stale(issue_key):
            return "stale"
        return "found"

    def _collect_issue_keys_from_tree(self, tree):
        keys = []
        for iid in tree.get_children():
            values = tree.item(iid, "values") or ()
            if values and str(values[0]).strip():
                keys.append(str(values[0]).strip())
        return keys

    def _set_bulk_buttons_enabled(self, enabled):
        state = tk.NORMAL if enabled else tk.DISABLED
        for btn in self.bulk_action_buttons:
            try:
                btn.configure(state=state)
            except Exception:
                pass

    def _update_tree_ai_status(self, tree, issue_key, status_text):
        for iid in tree.get_children():
            values = list(tree.item(iid, "values") or ())
            if values and str(values[0]).strip() == issue_key:
                while len(values) < 7:
                    values.append("")
                values[6] = status_text
                tree.item(iid, values=tuple(values))
                return

    def _update_issue_ai_status_all_trees(self, issue_key, status_text):
        self._update_tree_ai_status(self.tree_257, issue_key, status_text)
        self._update_tree_ai_status(self.tree_267, issue_key, status_text)

    def _compute_data_analysis_flags(self, issue, comments, rr_assignee, changelog_histories=None):
        fields = issue.fields
        now = datetime.now(timezone.utc)
        status_name = str(getattr(fields.status, "name", "") or "")
        status_lower = status_name.strip().lower()
        assignee_obj = fields.assignee if getattr(fields, "assignee", None) else None
        assignee_name = jira_user_display_name(assignee_obj, unassigned="")

        created_dt = parse_jira_datetime(getattr(fields, "created", None))
        updated_dt = parse_jira_datetime(getattr(fields, "updated", None))
        due_dt = parse_jira_date(getattr(fields, "duedate", None))

        flags = []
        metadata = {
            "created_days": None,
            "updated_days": None,
            "due_date": getattr(fields, "duedate", None),
        }

        has_comments = bool(comments)
        if created_dt is not None:
            created_days = (now - created_dt).days
            metadata["created_days"] = created_days
            no_traction = (not assignee_name) or (not has_comments)
            if created_days >= DATA_FLAG_NO_TRACTION_DAYS and no_traction:
                reasons = []
                if not assignee_name:
                    reasons.append("unassigned")
                if not has_comments:
                    reasons.append("no comments")
                reason_text = ", ".join(reasons) if reasons else "limited activity"
                flags.append(
                    f"No traction risk: created {created_days} days ago with {reason_text}."
                )

        if updated_dt is not None:
            updated_days = (now - updated_dt).days
            metadata["updated_days"] = updated_days
            if updated_days >= DATA_FLAG_STALE_UPDATED_DAYS:
                flags.append(
                    f"Stale update risk: last updated {updated_days} days ago."
                )

        assignee_acted = False
        if assignee_name:
            for c in comments:
                author = getattr(getattr(c, "author", None), "displayName", "")
                if str(author).strip().lower() == assignee_name.lower():
                    assignee_acted = True
                    break
            if not assignee_acted and changelog_histories:
                for history in changelog_histories:
                    author = getattr(getattr(history, "author", None), "displayName", "")
                    if str(author).strip().lower() == assignee_name.lower():
                        assignee_acted = True
                        break

        if status_lower in BACKLOG_STATUS_NAMES and rr_assignee is not None and assignee_acted:
            flags.append(
                "Transition required: assigned R&R owner has already acted, but Jira is still in Backlog."
            )

        if due_dt is not None and now.date() > due_dt.date() and status_lower not in DUE_DATE_ALLOWED_STATUSES:
            overdue_days = (now.date() - due_dt.date()).days
            flags.append(
                f"Due date breach: overdue by {overdue_days} days and status is '{status_name}'."
            )

        return {"flags": flags, "metadata": metadata}

    def _render_data_analysis_flags(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        text_widget = tab.get("data_flags_text")
        if text_widget is None:
            return
        flags = list(tab.get("data_flags", []))
        lines = []
        if flags:
            for idx, flag in enumerate(flags, 1):
                lines.append(f"{idx}. {flag}")
        else:
            lines.append("No data-analysis flags detected.")
        text_widget.configure(state=tk.NORMAL)
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", "\n".join(lines))
        text_widget.configure(state=tk.DISABLED)

    def _start_bulk_bundle_generation(self, tree, release_label, force=False):
        if self.bulk_job_running:
            messagebox.showwarning("Bulk Action", "Another bulk operation is already running.")
            return
        keys = self._collect_issue_keys_from_tree(tree)
        if not keys:
            messagebox.showinfo("Bulk Action", "No Jira keys found in this release list.")
            return
        self.bulk_job_running = True
        self._set_bulk_buttons_enabled(False)
        self._show_bulk_progress_ui(len(keys))
        self.status_var.set(f"{release_label}: starting bundle job ({len(keys)} issues)…")
        worker = threading.Thread(
            target=self._bulk_bundle_worker,
            args=(keys, release_label, force),
            daemon=True,
        )
        worker.start()

    def _bulk_bundle_worker(self, issue_keys, release_label, force=False):
        ok = 0
        skipped = 0
        failed = 0
        generated_keys = []
        n = len(issue_keys)
        for idx, issue_key in enumerate(issue_keys, 1):
            self.root.after(
                0,
                lambda i=idx, tot=n, k=issue_key, r=release_label: self._bulk_progress_tick(
                    i, tot, k, r, "Bundle"
                ),
            )
            try:
                out = self._generate_analysis_bundle(issue_key, notify=False, force=force)
                if out is None:
                    skipped += 1
                else:
                    ok += 1
                    generated_keys.append(issue_key)
            except Exception:
                failed += 1
        self.root.after(
            0,
            lambda r=release_label, o=ok, s=skipped, f=failed, g=list(generated_keys): self._finish_bulk_bundle_job(
                r, o, s, f, g
            ),
        )

    def _finish_bulk_bundle_job(self, release_label, ok, skipped, failed, generated_keys):
        self.bulk_job_running = False
        self._set_bulk_buttons_enabled(True)
        total = max(ok + skipped + failed, 1)
        self._bulk_progress_complete(total)
        msg = f"{release_label}: bundle job done. generated={ok}, skipped={skipped}, failed={failed}"
        self.status_var.set(msg)
        need_refresh = []
        try:
            for k in generated_keys:
                if self._needs_cursor_ai_regeneration(k, self._default_bundle_path(k))[0]:
                    need_refresh.append(k)
            if need_refresh:
                msg += f". AI result refresh needed for {len(need_refresh)} issue(s) (bundle newer than result or result missing)."
                self.status_var.set(msg)
                if messagebox.askyesno(
                    "Refresh AI results in Cursor",
                    f"{len(need_refresh)} issue(s) need an updated *_ai_result.json in Cursor "
                    "(missing file or older than the new bundle).\n\n"
                    "Copy a batch instruction (all paths) to the clipboard?",
                ):
                    self._copy_text_to_clipboard(self._build_bulk_cursor_ai_regeneration_prompt(need_refresh))
                    messagebox.showinfo("Clipboard", "Batch Cursor instructions copied to clipboard.")
        finally:
            self._hide_bulk_progress_ui()

    def _start_bulk_ai_load(self, tree, release_label):
        if self.bulk_job_running:
            messagebox.showwarning("Bulk Action", "Another bulk operation is already running.")
            return
        keys = self._collect_issue_keys_from_tree(tree)
        if not keys:
            messagebox.showinfo("Bulk Action", "No Jira keys found in this release list.")
            return
        self.bulk_job_running = True
        self._set_bulk_buttons_enabled(False)
        self._show_bulk_progress_ui(len(keys))
        self.status_var.set(f"{release_label}: loading AI results for {len(keys)} issues…")
        worker = threading.Thread(
            target=self._bulk_ai_load_worker,
            args=(tree, keys, release_label),
            daemon=True,
        )
        worker.start()

    def _bulk_ai_load_worker(self, tree, issue_keys, release_label):
        loaded = 0
        stale = 0
        missing = 0
        invalid = 0
        n = len(issue_keys)
        for idx, issue_key in enumerate(issue_keys, 1):
            self.root.after(
                0,
                lambda i=idx, tot=n, k=issue_key, r=release_label: self._bulk_progress_tick(
                    i, tot, k, r, "Load AI"
                ),
            )
            path = self._resolve_ai_result_path(issue_key)
            if not path:
                missing += 1
                self.root.after(0, lambda t=tree, k=issue_key: self._update_tree_ai_status(t, k, "missing"))
                continue
            try:
                with open(path, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                self.ai_result_index[issue_key] = normalize_analysis_payload(data)
                loaded += 1
                status_text = "stale" if self._is_ai_result_stale(issue_key) else "loaded"
                if status_text == "stale":
                    stale += 1
                self.root.after(0, lambda t=tree, k=issue_key, s=status_text: self._update_tree_ai_status(t, k, s))
            except Exception:
                invalid += 1
                self.root.after(0, lambda t=tree, k=issue_key: self._update_tree_ai_status(t, k, "invalid"))
        self.root.after(
            0,
            lambda r=release_label, ld=loaded, st=stale, ms=missing, inv=invalid, tot=n: self._finish_bulk_job(
                f"{r}: AI load done. loaded={ld}, stale={st}, missing={ms}, invalid={inv}",
                bulk_total=tot,
            ),
        )

    def _finish_bulk_job(self, status_message, bulk_total=None):
        self.bulk_job_running = False
        self._set_bulk_buttons_enabled(True)
        if bulk_total is not None:
            self._bulk_progress_complete(max(int(bulk_total), 1))
        self.status_var.set(status_message)
        if bulk_total is not None:
            self._hide_bulk_progress_ui()

    def _copy_text_to_clipboard(self, text):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(str(text))
            self.root.update_idletasks()
        except Exception as exc:
            messagebox.showerror("Clipboard", f"Could not copy to clipboard: {exc}")

    def _offer_copy_bundle_path(self, path, title="Copy bundle path"):
        if not path:
            return
        if not messagebox.askyesno(
            title,
            "Copy the full analysis bundle path to the clipboard?\n\n"
            f"{path}",
        ):
            return
        self._copy_text_to_clipboard(path)
        messagebox.showinfo("Clipboard", "Path copied to clipboard.")

    def _needs_cursor_ai_regeneration(self, issue_key, bundle_path=None):
        """
        True if *_ai_result.json is missing or older than the analysis bundle file.
        Cursor must rerun analysis and save a new result when this is True.
        """
        bundle_path = bundle_path or self._resolve_bundle_path(issue_key)
        if not bundle_path or not os.path.isfile(bundle_path):
            return False, "no_bundle"
        result_path = self._resolve_ai_result_path(issue_key)
        if not result_path:
            return True, "ai_result_missing"
        try:
            if os.path.getmtime(result_path) < os.path.getmtime(bundle_path):
                return True, "ai_result_older_than_bundle"
        except OSError:
            return True, "mtime_compare_failed"
        return False, "ok"

    def _build_cursor_ai_regeneration_prompt(self, issue_key, bundle_path):
        result_path = self._default_ai_result_path(issue_key)
        return (
            "R&R Jira workflow — regenerate AI result from latest analysis bundle\n\n"
            f"Issue: {issue_key}\n\n"
            "1) Open this file in Cursor (latest bundle):\n"
            f"   {bundle_path}\n\n"
            "2) Analyze it and produce JSON matching the GUI schema (data_analysis, technical_analysis, "
            "current_vs_proposed_changes).\n\n"
            "3) Save the outcome to this exact path (overwrite if present):\n"
            f"   {result_path}\n\n"
            "4) In the GUI, use \"Load+Apply AI Result JSON\" on this issue (or rely on auto-load when opening the tab).\n"
        )

    def _build_bulk_cursor_ai_regeneration_prompt(self, issue_keys):
        lines = [
            "R&R Jira workflow — refresh AI results after bulk bundle generation",
            "",
            "For each issue below: analyze the bundle file in Cursor, then save *_ai_result.json next to it.",
            "",
        ]
        for k in issue_keys:
            bp = self._default_bundle_path(k)
            ap = self._default_ai_result_path(k)
            lines.append(f"{k}")
            lines.append(f"  bundle:  {bp}")
            lines.append(f"  result:  {ap}")
            lines.append("")
        return "\n".join(lines)

    def _prompt_cursor_ai_regeneration_if_needed(self, issue_key, bundle_path):
        need, reason = self._needs_cursor_ai_regeneration(issue_key, bundle_path)
        if not need:
            return
        label = reason.replace("_", " ")
        if not messagebox.askyesno(
            "AI result refresh needed",
            "The analysis bundle is newer than the saved AI result, or the AI result file is missing.\n"
            "Cursor should rerun analysis and save a new JSON.\n\n"
            f"Reason: {label}\n\n"
            "Copy step-by-step paths and instructions to the clipboard?",
        ):
            return
        self._copy_text_to_clipboard(self._build_cursor_ai_regeneration_prompt(issue_key, bundle_path))
        messagebox.showinfo("Clipboard", "Cursor regeneration instructions copied to clipboard.")

    def _open_issue_from_tree(self, event):
        tree = event.widget
        selected = tree.selection()
        if not selected:
            return
        values = tree.item(selected[0], "values")
        if not values:
            return
        issue_key = str(values[0]).strip()
        if issue_key:
            self._open_issue_tab(issue_key, source_tree=tree)

    def _get_adjacent_issue_key(self, tree, current_issue_key, step=1):
        items = list(tree.get_children())
        keys = []
        for iid in items:
            values = tree.item(iid, "values") or ()
            if values and str(values[0]).strip():
                keys.append(str(values[0]).strip())
        if not keys:
            return None
        try:
            idx = keys.index(str(current_issue_key).strip())
        except ValueError:
            return None
        target = idx + int(step)
        if target < 0 or target >= len(keys):
            return None
        return keys[target]

    def _open_next_issue_in_same_tab(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        source_tree = tab.get("source_tree")
        if source_tree is None:
            messagebox.showinfo("Next Jira", "Next Jira navigation is available only for issues opened from a release list.")
            return
        next_key = self._get_adjacent_issue_key(source_tree, issue_key, step=1)
        if not next_key:
            messagebox.showinfo("Next Jira", "This is the last issue in the current release list.")
            return
        self._close_issue_tab(issue_key)
        self.root.update_idletasks()
        self._open_issue_tab(next_key, source_tree=source_tree)

    def _open_issue_tab(self, issue_key, source_tree=None):
        if issue_key in self.issue_tabs:
            self.notebook.select(self.issue_tabs[issue_key]["frame"])
            return
        if issue_key in self._issue_tab_loading:
            return

        self._issue_tab_loading.add(issue_key)
        frame = ttk.Frame(self.notebook, padding=8)
        self._pending_load_by_frame[frame] = issue_key
        self.issue_tab_seq += 1
        self.notebook.add(frame, text=f"{issue_key}  ×")
        self.notebook.select(frame)
        loading_wrap = ttk.Frame(frame)
        loading_wrap.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            loading_wrap,
            text=f"Loading {issue_key} from Jira…",
            font=("TkDefaultFont", 10),
        ).pack(expand=True, pady=40)

        def work():
            try:
                with self._jira_lock:
                    issue = self.jira.issue(
                        issue_key,
                        fields="summary,status,assignee,components,description,created,updated,duedate,attachment,comment,labels,fixVersions,priority,reporter,issuelinks",
                    )
                    comments = list(getattr(getattr(issue.fields, "comment", None), "comments", []) or [])
                    transitions = self.jira.transitions(issue)
                    issue_links_analysis = self.compute_issue_links_analysis(issue)
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._issue_tab_load_failed(issue_key, frame, e))
                return
            self.root.after(
                0,
                lambda: self._issue_tab_load_succeeded(
                    issue_key, source_tree, frame, issue, comments, transitions, issue_links_analysis
                ),
            )

        threading.Thread(target=work, daemon=True).start()

    def _issue_tab_load_failed(self, issue_key, frame, exc):
        self._issue_tab_loading.discard(issue_key)
        self._pending_load_by_frame.pop(frame, None)
        try:
            if frame.winfo_exists():
                self.notebook.forget(frame)
        except Exception:
            pass
        messagebox.showerror("Issue Load Error", f"Failed to load {issue_key}: {exc}")

    def _issue_tab_load_succeeded(
        self, issue_key, source_tree, frame, issue, comments, transitions, issue_links_analysis
    ):
        self._issue_tab_loading.discard(issue_key)
        self._pending_load_by_frame.pop(frame, None)
        if issue_key in self.issue_tabs:
            try:
                if frame.winfo_exists():
                    self.notebook.forget(frame)
            except Exception:
                pass
            return
        try:
            if not frame.winfo_exists():
                return
        except Exception:
            return
        for w in frame.winfo_children():
            w.destroy()
        self._populate_issue_tab_frame(
            issue_key, source_tree, frame, issue, comments, transitions, issue_links_analysis
        )

    def _populate_issue_tab_frame(
        self, issue_key, source_tree, frame, issue, comments, transitions, issue_links_analysis
    ):
        # Header block
        summary = issue.fields.summary or ""
        status_name = getattr(issue.fields.status, "name", "")
        assignee_obj = issue.fields.assignee if issue.fields.assignee else None
        assignee_name = jira_user_display_name(assignee_obj)
        issue_components = [c.name for c in (issue.fields.components or [])]
        component_text = ", ".join(issue_components) if issue_components else "(none)"

        top = ttk.Frame(frame)
        top.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(top, text=f"{issue_key}: {summary}", font=("TkDefaultFont", 10, "bold")).pack(anchor=tk.W)

        action_row = ttk.Frame(top)
        action_row.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(
            action_row,
            text="Open in Jira",
            command=lambda k=issue_key: webbrowser.open(f"{JIRA_SERVER}/browse/{k}")
        ).pack(side=tk.LEFT)
        ttk.Button(
            action_row,
            text="Next Jira",
            command=lambda k=issue_key: self._open_next_issue_in_same_tab(k),
        ).pack(side=tk.LEFT, padx=(8, 0))

        verify_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            action_row,
            text="Verified by reviewer (required before update)",
            variable=verify_var,
        ).pack(side=tk.LEFT, padx=(14, 0))
        ttk.Button(
            action_row,
            text="Generate Analysis Bundle",
            command=lambda: self._generate_analysis_bundle(issue_key),
        ).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Button(
            action_row,
            text="Force Regenerate Bundle",
            command=lambda: self._generate_analysis_bundle(issue_key, force=True),
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(
            action_row,
            text="Load+Apply AI Result JSON (GUI only)",
            command=lambda: self._load_ai_result_json(issue_key),
        ).pack(side=tk.LEFT, padx=(8, 0))

        # R&R team assignment policy warning
        rr_components_on_issue = [c for c in issue_components if is_in_rr_components(c)]
        rr_assignee = resolve_assignee_from_fields(assignee_obj)
        data_flags_info = self._compute_data_analysis_flags(issue, comments, rr_assignee)
        policy_text, policy_fg = self._assignment_policy_message(rr_components_on_issue, rr_assignee, status_name)
        policy_label = ttk.Label(top, text=policy_text, foreground=policy_fg)
        policy_label.pack(anchor=tk.W, pady=(4, 0))

        # Data pane: compact controls + collapsible flags/links; Technical Analysis gets remaining vertical space.
        data_pane = ttk.Frame(frame, padding=4)
        data_pane.pack(fill=tk.X, pady=(2, 4))
        data_pane.columnconfigure(0, weight=2)
        data_pane.columnconfigure(1, weight=2)
        data_pane.columnconfigure(2, weight=1)
        data_pane.columnconfigure(3, weight=0)

        ttk.Label(data_pane, text="Rule-based Data Analysis", font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Label(
            data_pane,
            text="Controls below are prefilled with existing values. Loading AI result replaces with suggested values.",
        ).grid(row=0, column=1, columnspan=4, sticky="w")

        assignee_banner_text = self._assignee_banner_text(assignee_obj, assignee_name, rr_assignee)
        assignee_current_label = ttk.Label(
            data_pane,
            text=assignee_banner_text,
            font=("TkDefaultFont", 9, "bold"),
            foreground="#1565c0",
        )
        assignee_current_label.grid(row=1, column=0, columnspan=5, sticky="w", pady=(4, 2))

        user_display = [u["display_name"] for u in USERS]
        combo_values = [ASSIGNEE_COMBO_PLACEHOLDER] + user_display
        assign_var = tk.StringVar()
        assign_box = ttk.Combobox(data_pane, textvariable=assign_var, values=combo_values, state="readonly", width=36)
        self._set_default_assignee(assign_box, assignee_obj)
        assign_box.bind("<<ComboboxSelected>>", lambda _e: self._render_preview(issue_key))

        update_assignee_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(data_pane, text="Assignee", variable=update_assignee_var).grid(row=2, column=0, sticky="w", padx=(0, 8))
        assign_box.grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=(2, 0))

        mode_var = tk.StringVar(value="replace")
        selected_components_var = tk.StringVar(value=", ".join(issue_components) if issue_components else "(none)")
        comp_row = ttk.Frame(data_pane)
        comp_row.grid(row=3, column=1, sticky="ew", padx=(0, 8), pady=(2, 0))
        comp_entry = ttk.Entry(comp_row, textvariable=selected_components_var, state="readonly")
        comp_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            comp_row,
            text="Select...",
            command=lambda: self._open_component_selector(issue_key),
        ).pack(side=tk.LEFT, padx=(6, 0))

        update_components_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(data_pane, text="Suggested Component(s)", variable=update_components_var).grid(row=2, column=1, sticky="w")

        transition_map = {t["name"]: t["id"] for t in transitions}
        transition_var = tk.StringVar()
        transition_box = ttk.Combobox(
            data_pane,
            textvariable=transition_var,
            values=list(transition_map.keys()),
            state="readonly",
            width=22,
        )
        transition_box.grid(row=3, column=2, sticky="ew", padx=(0, 8), pady=(2, 0))
        transition_box.bind("<<ComboboxSelected>>", lambda _e: self._render_preview(issue_key))
        if status_name and status_name not in transition_map:
            transition_box["values"] = [status_name] + list(transition_map.keys())
        transition_var.set(status_name)
        update_state_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(data_pane, text="State", variable=update_state_var).grid(row=2, column=2, sticky="w")

        ttk.Button(
            data_pane,
            text="Apply Selected Data Updates",
            command=lambda: self._apply_selected_updates(issue_key),
        ).grid(row=2, column=3, rowspan=2, sticky="nsw", pady=(2, 0))

        _has_data_flags = bool(data_flags_info.get("flags"))
        data_flags_outer, data_flags_body, data_flags_set_expanded = self._make_collapsible_section(
            data_pane, "Data Analysis Flags", default_expanded=_has_data_flags
        )
        data_flags_text = tk.Text(data_flags_body, wrap=tk.WORD, height=3)
        data_flags_scroll = ttk.Scrollbar(data_flags_body, orient=tk.VERTICAL, command=data_flags_text.yview)
        data_flags_text.configure(yscrollcommand=data_flags_scroll.set)
        data_flags_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        data_flags_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        data_flags_text.configure(state=tk.DISABLED)
        data_flags_outer.grid(row=4, column=0, columnspan=5, sticky="ew", pady=(4, 0))

        issue_links_outer, issue_links_body, _ = self._make_collapsible_section(
            data_pane, "Issue links (Jira)", default_expanded=False
        )
        issue_links_wrap = ttk.Frame(issue_links_body)
        issue_links_wrap.pack(fill=tk.BOTH, expand=True)
        issue_links_text = tk.Text(issue_links_wrap, wrap=tk.WORD, height=4, bg="#f5f5f5")
        issue_links_scroll = ttk.Scrollbar(issue_links_wrap, orient=tk.VERTICAL, command=issue_links_text.yview)
        issue_links_text.configure(yscrollcommand=issue_links_scroll.set)
        issue_links_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        issue_links_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        issue_links_text.insert("1.0", issue_links_analysis.get("jira_section_text", ""))
        issue_links_text.configure(state=tk.DISABLED)
        issue_links_outer.grid(row=5, column=0, columnspan=5, sticky="ew", pady=(2, 2))

        # Technical Analysis: primary workspace (expand=True consumes remaining window height).
        right = ttk.Frame(frame, padding=4)
        right.pack(fill=tk.BOTH, expand=True)

        ttk.Label(right, text="Technical Analysis", font=("TkDefaultFont", 10, "bold")).pack(anchor=tk.W)

        cvspc_collapsible_outer, cvspc_body, _ = self._make_collapsible_section(
            right, "Current vs Proposed Changes", default_expanded=True
        )
        cvspc_section = ttk.Frame(cvspc_body)
        preview_wrap = ttk.Frame(cvspc_section)
        preview_wrap.pack(fill=tk.BOTH, expand=False, pady=(0, 4))
        current_preview = tk.Text(preview_wrap, wrap=tk.WORD, height=10, width=48)
        proposed_preview = tk.Text(preview_wrap, wrap=tk.WORD, height=10, width=48)
        current_preview.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        proposed_preview.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        cvspc_section.pack(fill=tk.BOTH, expand=False)

        comment_collapsible_outer, comment_body, _ = self._make_collapsible_section(
            right, "Jira Comment (Editable)", default_expanded=True
        )
        comment_text = tk.Text(comment_body, wrap=tk.WORD, height=8)
        comment_text.pack(fill=tk.BOTH, expand=False, pady=(0, 6))
        comment_text.insert("1.0", self._default_comment_template(issue, rr_components_on_issue, policy_text))
        comment_text.bind("<KeyRelease>", lambda _e: self._render_preview(issue_key))
        ttk.Button(
            comment_body,
            text="Add Comment to Jira",
            command=lambda: self._add_comment(issue_key),
        ).pack(anchor=tk.W)

        ai_collapsible_outer, ai_body, _ = self._make_collapsible_section(
            right, "AI-assisted Technical Analysis Output", default_expanded=True
        )
        ai_analysis_wrap = ttk.Frame(ai_body)
        ai_analysis_wrap.pack(fill=tk.BOTH, expand=True, pady=(0, 0))
        ai_analysis_text = tk.Text(ai_analysis_wrap, wrap=tk.WORD, height=9)
        ai_analysis_scroll = ttk.Scrollbar(ai_analysis_wrap, orient=tk.VERTICAL, command=ai_analysis_text.yview)
        ai_analysis_text.configure(yscrollcommand=ai_analysis_scroll.set)
        ai_analysis_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ai_analysis_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        code_collapsible_outer, code_body, _ = self._make_collapsible_section(
            right, "Code Analysis (Deep Path Proof)", default_expanded=True
        )
        code_analysis_wrap = ttk.Frame(code_body)
        code_analysis_wrap.pack(fill=tk.BOTH, expand=True, pady=(0, 0))
        code_analysis_text = tk.Text(code_analysis_wrap, wrap=tk.WORD, height=18)
        code_analysis_scroll = ttk.Scrollbar(code_analysis_wrap, orient=tk.VERTICAL, command=code_analysis_text.yview)
        code_analysis_text.configure(yscrollcommand=code_analysis_scroll.set)
        code_analysis_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        code_analysis_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        cvspc_collapsible_outer.pack(fill=tk.BOTH, expand=False)
        comment_collapsible_outer.pack(fill=tk.BOTH, expand=False)
        ai_collapsible_outer.pack(fill=tk.BOTH, expand=True)
        code_collapsible_outer.pack(fill=tk.BOTH, expand=True)

        self.issue_tabs[issue_key] = {
            "issue": issue,
            "frame": frame,
            "source_tree": source_tree,
            "verify_var": verify_var,
            "policy_label": policy_label,
            "assignee_current_label": assignee_current_label,
            "assign_box": assign_box,
            "assign_var": assign_var,
            "mode_var": mode_var,
            "transition_box": transition_box,
            "transition_var": transition_var,
            "transition_map": transition_map,
            "update_assignee_var": update_assignee_var,
            "update_state_var": update_state_var,
            "update_components_var": update_components_var,
            "selected_components": list(issue_components),
            "selected_components_var": selected_components_var,
            "comment_text": comment_text,
            "last_ai_data": None,
            "ai_analysis_text": ai_analysis_text,
            "code_analysis_text": code_analysis_text,
            "cvspc_collapsible_outer": cvspc_collapsible_outer,
            "comment_collapsible_outer": comment_collapsible_outer,
            "cvspc_section": cvspc_section,
            "current_preview": current_preview,
            "proposed_preview": proposed_preview,
            "data_flags": list(data_flags_info.get("flags", [])),
            "data_flags_meta": dict(data_flags_info.get("metadata", {})),
            "data_flags_text": data_flags_text,
            "data_flags_set_expanded": data_flags_set_expanded,
            "issue_links_analysis": issue_links_analysis,
            "issue_links_text": issue_links_text,
            "current_state": {
                "status": status_name,
                "assignee": assignee_name,
                "components": list(issue_components),
                "created": getattr(issue.fields, "created", ""),
                "updated": getattr(issue.fields, "updated", ""),
                "due_date": getattr(issue.fields, "duedate", None),
            },
        }
        # If Cursor already produced an AI result file, pick it automatically.
        self._auto_load_ai_result(issue_key, silent=True)
        self._render_data_analysis_flags(issue_key)
        self._render_ai_analysis(issue_key)
        self._render_preview(issue_key)

    def _close_issue_tab(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        frame = tab.get("frame")
        try:
            if frame is not None:
                self.notebook.forget(frame)
        finally:
            self.issue_tabs.pop(issue_key, None)

    def _issue_key_from_frame(self, frame):
        for key, tab in self.issue_tabs.items():
            if tab.get("frame") == frame:
                return key
        return None

    def _on_notebook_click(self, event):
        """
        Close issue tabs when the user clicks on the tab-close area (×).
        """
        try:
            tab_index = self.notebook.index(f"@{event.x},{event.y}")
        except Exception:
            return

        tab_bbox = self.notebook.bbox(tab_index)
        if not tab_bbox:
            return
        x, y, w, h = tab_bbox

        # Only trigger close when click is near tab right edge where "×" is rendered.
        if event.x < (x + w - 18):
            return

        tabs = self.notebook.tabs()
        if tab_index < 0 or tab_index >= len(tabs):
            return
        frame = self.notebook.nametowidget(tabs[tab_index])
        issue_key = self._issue_key_from_frame(frame)
        if not issue_key:
            issue_key = self._pending_load_by_frame.get(frame)
        if not issue_key:
            return
        if issue_key in self._issue_tab_loading and issue_key not in self.issue_tabs:
            self._pending_load_by_frame.pop(frame, None)
            self._issue_tab_loading.discard(issue_key)
            try:
                self.notebook.forget(frame)
            except Exception:
                pass
            return "break"
        self._close_issue_tab(issue_key)
        return "break"

    def _assignment_policy_message(self, rr_components_on_issue, rr_assignee, status_name):
        """Return (message, foreground_color) for the assignment policy line."""
        allow_non_rr = status_allows_non_rr_assignee(status_name)
        if rr_components_on_issue and rr_assignee is None and not allow_non_rr:
            return (
                "ACTION REQUIRED: Component is in R&R_Components but assignee is not in R&R team. "
                "Select an R&R user in the dropdown to apply, or adjust components/status per process.",
                "#b00020",
            )
        if rr_components_on_issue and rr_assignee is None and allow_non_rr:
            return (
                "Assignment policy: R&R component with external assignee — allowed for this status "
                "(Closed, In Verification, Ready for verification, Waiting for build).",
                "#1b5e20",
            )
        return ("Assignment policy check: OK", "#1b5e20")

    def _assignee_banner_text(self, assignee_obj, assignee_name, rr_resolved):
        """Readable line for the Data Analysis pane: always show Jira assignee display name."""
        name = str(assignee_name or "").strip()
        if not name or name == "(unassigned)":
            name = jira_user_display_name(assignee_obj)
        if assignee_obj and rr_resolved is None and name != "(unassigned)":
            return f"Current Jira assignee: {name} — external (not in R&R allowlist)"
        return f"Current Jira assignee: {name}"

    def _set_default_assignee(self, assign_box, assignee_obj):
        """Select R&R user in dropdown when they match; otherwise placeholder (never wrong R&R default)."""
        resolved = resolve_assignee_from_fields(assignee_obj)
        values = list(assign_box["values"])
        if not values:
            return
        if resolved:
            target = resolved["display_name"]
            try:
                idx = values.index(target)
                assign_box.current(idx)
                return
            except ValueError:
                pass
        try:
            assign_box.current(0)
        except Exception:
            pass

    def _parse_selected_user(self, combo_text):
        if not combo_text:
            return None
        t = combo_text.strip()
        if not t or t == ASSIGNEE_COMBO_PLACEHOLDER.strip():
            return None
        for user in USERS:
            if user["display_name"].lower() == t.lower():
                return user
        return None

    def _check_verified(self, issue_key, action_label):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return False
        if tab["verify_var"].get():
            return True
        messagebox.showwarning("Verification Required", f"Mark 'Verified by reviewer' before {action_label}.")
        return False

    def _assign_issue(self, issue_key):
        if not self._check_verified(issue_key, "assignment"):
            return
        tab = self.issue_tabs.get(issue_key)
        combo_text = tab["assign_var"].get() if tab else ""
        user = self._parse_selected_user(combo_text)
        if not user:
            messagebox.showwarning(
                "Assignment",
                f"Choose a user from the R&R list (not «{ASSIGNEE_COMBO_PLACEHOLDER}»).",
            )
            return
        if not messagebox.askyesno("Confirm Assignment", f"Assign {issue_key} to {user['display_name']}?"):
            return
        try:
            issue = self.jira.issue(issue_key)
            self.jira.assign_issue(issue, user["username"])
            messagebox.showinfo("Assignment", f"{issue_key} assigned to {user['display_name']}.")
            self._reload_issue_state(issue_key)
            self._render_preview(issue_key)
            self._refresh_release_tabs()
        except Exception as exc:
            messagebox.showerror("Assignment Failed", str(exc))

    def _update_selected_components_display(self, tab):
        selected = tab.get("selected_components", [])
        tab["selected_components_var"].set(", ".join(selected) if selected else "(none)")

    def _open_component_selector(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        selected_now = list(tab.get("selected_components", []))
        options = sorted(set(RR_COMPONENTS + tab["current_state"].get("components", []) + selected_now))

        popup = tk.Toplevel(self.root)
        popup.title(f"Select Suggested Components - {issue_key}")
        popup.geometry("540x420")
        popup.transient(self.root)
        popup.grab_set()

        ttk.Label(popup, text="Select one or more suggested components:", padding=8).pack(anchor=tk.W)
        list_wrap = ttk.Frame(popup, padding=(8, 0, 8, 8))
        list_wrap.pack(fill=tk.BOTH, expand=True)
        lb = tk.Listbox(list_wrap, selectmode=tk.MULTIPLE, exportselection=False)
        sb = ttk.Scrollbar(list_wrap, orient=tk.VERTICAL, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        for item in options:
            lb.insert(tk.END, item)
        option_to_idx = {name: idx for idx, name in enumerate(options)}
        for comp in selected_now:
            idx = option_to_idx.get(comp)
            if idx is not None:
                lb.selection_set(idx)

        btn_row = ttk.Frame(popup, padding=8)
        btn_row.pack(fill=tk.X)

        def apply_selection():
            chosen = [lb.get(i) for i in lb.curselection()]
            tab["selected_components"] = chosen
            self._update_selected_components_display(tab)
            self._render_preview(issue_key)
            popup.destroy()

        ttk.Button(btn_row, text="Apply", command=apply_selection).pack(side=tk.LEFT)
        ttk.Button(btn_row, text="Cancel", command=popup.destroy).pack(side=tk.LEFT, padx=(8, 0))

    def _apply_components(self, issue_key):
        if not self._check_verified(issue_key, "component update"):
            return
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        mode = tab["mode_var"].get()
        selected = list(tab.get("selected_components", []))
        if not selected:
            messagebox.showwarning("Components", "Select one or more components.")
            return
        try:
            issue = self.jira.issue(issue_key)
            current_names = [c.name for c in (issue.fields.components or [])]
            if mode == "replace":
                final_names = selected
            else:
                merged = list(current_names)
                for comp in selected:
                    if comp not in merged:
                        merged.append(comp)
                final_names = merged
            payload = [{"name": name} for name in final_names]
            issue.update(fields={"components": payload})
            messagebox.showinfo("Components", f"Updated components on {issue_key}.")
            self._reload_issue_state(issue_key)
            self._render_preview(issue_key)
            self._refresh_release_tabs()
        except Exception as exc:
            messagebox.showerror("Component Update Failed", str(exc))

    def _apply_transition(self, issue_key):
        if not self._check_verified(issue_key, "status transition"):
            return
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        transition_map = tab["transition_map"]
        transition_name = tab["transition_var"].get()
        if not transition_name or transition_name not in transition_map:
            messagebox.showwarning("Transition", "Select a valid transition.")
            return
        if not messagebox.askyesno("Confirm Transition", f"Apply transition '{transition_name}' on {issue_key}?"):
            return
        try:
            issue = self.jira.issue(issue_key)
            self.jira.transition_issue(issue, transition_map[transition_name])
            messagebox.showinfo("Transition", f"Transition '{transition_name}' applied to {issue_key}.")
            self._reload_issue_state(issue_key)
            self._render_preview(issue_key)
            self._refresh_release_tabs()
        except Exception as exc:
            messagebox.showerror("Transition Failed", str(exc))

    def _apply_selected_updates(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        selected_actions = []
        if tab["update_assignee_var"].get():
            selected_actions.append(("assignee", self._assign_issue))
        if tab["update_components_var"].get():
            selected_actions.append(("components", self._apply_components))
        if tab["update_state_var"].get():
            selected_actions.append(("state", self._apply_transition))
        if not selected_actions:
            messagebox.showwarning("Data Analysis", "Select at least one 'Apply ... update' checkbox.")
            return
        for _, action in selected_actions:
            action(issue_key)

    def _add_comment(self, issue_key):
        if not self._check_verified(issue_key, "adding comment"):
            return
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        comment = tab["comment_text"].get("1.0", tk.END).strip()
        if not comment:
            messagebox.showwarning("Comment", "Comment is empty.")
            return
        if not messagebox.askyesno("Confirm Comment", f"Add comment to {issue_key}?"):
            return
        try:
            issue = self.jira.issue(issue_key)
            self.jira.add_comment(issue, comment)
            messagebox.showinfo("Comment", f"Comment added to {issue_key}.")
            self._render_preview(issue_key)
        except Exception as exc:
            messagebox.showerror("Comment Failed", str(exc))

    def _reload_issue_state(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        try:
            issue = self.jira.issue(
                issue_key,
                fields="status,assignee,components,created,updated,duedate,comment,issuelinks",
            )
            comments = list(getattr(getattr(issue.fields, "comment", None), "comments", []) or [])
            transitions = self.jira.transitions(issue)
        except Exception:
            return

        tab["issue"] = issue
        ila = self.compute_issue_links_analysis(issue)
        tab["issue_links_analysis"] = ila
        self._refresh_issue_links_pane(issue_key)

        status_name = getattr(issue.fields.status, "name", "")
        assignee_obj = issue.fields.assignee if issue.fields.assignee else None
        assignee_name = jira_user_display_name(assignee_obj)
        issue_components = [c.name for c in (issue.fields.components or [])]
        rr_components_on_issue = [c for c in issue_components if is_in_rr_components(c)]
        rr_assignee = resolve_assignee_from_fields(assignee_obj)
        data_flags_info = self._compute_data_analysis_flags(issue, comments, rr_assignee)
        tab["current_state"] = {
            "status": status_name,
            "assignee": assignee_name,
            "components": list(issue_components),
            "created": getattr(issue.fields, "created", ""),
            "updated": getattr(issue.fields, "updated", ""),
            "due_date": getattr(issue.fields, "duedate", None),
        }
        tab["data_flags"] = list(data_flags_info.get("flags", []))
        tab["data_flags_meta"] = dict(data_flags_info.get("metadata", {}))
        self._render_data_analysis_flags(issue_key)
        set_df = tab.get("data_flags_set_expanded")
        if callable(set_df):
            set_df(bool(tab.get("data_flags")))
        policy_label = tab.get("policy_label")
        if policy_label is not None:
            policy_text, policy_fg = self._assignment_policy_message(rr_components_on_issue, rr_assignee, status_name)
            policy_label.configure(text=policy_text, foreground=policy_fg)
        assignee_banner = tab.get("assignee_current_label")
        if assignee_banner is not None:
            assignee_banner.configure(text=self._assignee_banner_text(assignee_obj, assignee_name, rr_assignee))
        assign_box = tab.get("assign_box")
        if assign_box is not None:
            self._set_default_assignee(assign_box, assignee_obj)
        transition_map = {t["name"]: t["id"] for t in transitions}
        tab["transition_map"] = transition_map
        if status_name and status_name not in transition_map:
            tab["transition_box"]["values"] = [status_name] + list(transition_map.keys())
        else:
            tab["transition_box"]["values"] = list(transition_map.keys())
        if tab["transition_var"].get() not in transition_map:
            tab["transition_var"].set(status_name)

    def _refresh_issue_links_pane(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        w = tab.get("issue_links_text")
        if w is None:
            return
        ila = tab.get("issue_links_analysis") or {}
        txt = ila.get("jira_section_text") or "(no issue links analysis)"
        w.configure(state=tk.NORMAL)
        w.delete("1.0", tk.END)
        w.insert("1.0", txt)
        w.configure(state=tk.DISABLED)

    def _make_collapsible_section(self, parent, title, default_expanded=True):
        """
        Header row toggles visibility of body. Header shows ▼ expanded / ▶ collapsed.
        Caller packs children into the returned body frame. Caller packs or grids outer into parent.
        Third return value is set_expanded(bool) to programmatically show or hide the body.
        """
        outer = ttk.Frame(parent)
        expanded = tk.BooleanVar(value=default_expanded)
        body = ttk.Frame(outer)
        hdr = ttk.Button(outer)

        def _sync():
            prefix = "▼ " if expanded.get() else "▶ "
            hdr.configure(text=prefix + title)
            body.pack_forget()
            if expanded.get():
                body.pack(fill=tk.BOTH, expand=True, pady=(2, 6))

        def on_toggle():
            expanded.set(not expanded.get())
            _sync()

        def set_expanded(value: bool):
            expanded.set(bool(value))
            _sync()

        hdr.configure(command=on_toggle)
        hdr.pack(fill=tk.X, pady=(0, 2))
        _sync()
        return outer, body, set_expanded

    def _render_preview(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        current = tab["current_state"]
        flags = list(tab.get("data_flags", []))
        selected_user = self._parse_selected_user(tab["assign_var"].get())
        selected_components = list(tab.get("selected_components", []))
        mode = tab["mode_var"].get()
        transition_name = tab["transition_var"].get()
        comment = tab["comment_text"].get("1.0", tk.END).strip()

        if mode == "replace":
            proposed_components = selected_components if selected_components else list(current["components"])
        else:
            merged = list(current["components"])
            for comp in selected_components:
                if comp not in merged:
                    merged.append(comp)
            proposed_components = merged

        proposed_assignee = selected_user["display_name"] if selected_user else current["assignee"]
        proposed_status = transition_name if transition_name else current["status"]

        current_text = (
            f"Current Assignee:\n{current['assignee']}\n\n"
            f"Current Components ({len(current['components'])}):\n{', '.join(current['components']) or '(none)'}\n\n"
            f"Current Status:\n{current['status']}\n\n"
            f"Created:\n{str(current.get('created') or '(n/a)')[:19]}\n\n"
            f"Updated:\n{str(current.get('updated') or '(n/a)')[:19]}\n\n"
            f"Due Date:\n{current.get('due_date') or '(none)'}\n"
        )
        proposed_text = (
            f"Proposed Assignee:\n{proposed_assignee}\n\n"
            f"Proposed Components ({len(proposed_components)}):\n{', '.join(proposed_components) or '(none)'}\n\n"
            f"Proposed Status:\n{proposed_status}\n\n"
            f"Comment Length:\n{len(comment)} characters\n\n"
            f"Data Flags:\n{len(flags)}"
        )

        for widget, text in ((tab["current_preview"], current_text), (tab["proposed_preview"], proposed_text)):
            widget.configure(state=tk.NORMAL)
            widget.delete("1.0", tk.END)
            widget.insert("1.0", text)
            widget.configure(state=tk.DISABLED)

    def _extract_attachment_summaries(self, issue_key):
        issue_dir = os.path.join(SCRIPT_DIR, "..", "generated", "attachments", issue_key)
        issue_dir = os.path.abspath(issue_dir)
        output = {"attachment_dir": issue_dir, "analysis_files": [], "raw_files": []}
        if not os.path.isdir(issue_dir):
            return output

        for dirpath, _, filenames in os.walk(issue_dir):
            for name in sorted(filenames):
                full = os.path.join(dirpath, name)
                if name.endswith(".analysis.json"):
                    output["analysis_files"].append(full)
                else:
                    output["raw_files"].append(full)
        return output

    def _safe_archive_extract_path(self, base_dir, member_name):
        target = os.path.abspath(os.path.join(base_dir, member_name))
        base_abs = os.path.abspath(base_dir)
        if target.startswith(base_abs + os.sep) or target == base_abs:
            return target
        return None

    def _download_and_extract_attachments(self, issue, issue_key):
        issue_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated", "attachments", issue_key))
        os.makedirs(issue_dir, exist_ok=True)
        attachments = list(getattr(issue.fields, "attachment", []) or [])
        report = {
            "issue_key": issue_key,
            "attachment_dir": issue_dir,
            "downloaded": [],
            "extracted": [],
            "errors": [],
        }
        for idx, att in enumerate(attachments, 1):
            name = str(getattr(att, "filename", f"attachment_{idx}"))
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
            local_path = os.path.join(issue_dir, f"{idx:02d}_{safe_name}")
            try:
                data = att.get()
                with open(local_path, "wb") as fp:
                    fp.write(data)
                report["downloaded"].append(local_path)
            except Exception as exc:
                report["errors"].append(f"download failed for {name}: {exc}")
                continue

            lower = safe_name.lower()
            extract_dir = local_path + "_extracted"
            try:
                if lower.endswith(".zip"):
                    os.makedirs(extract_dir, exist_ok=True)
                    with zipfile.ZipFile(local_path, "r") as zf:
                        for member in zf.infolist():
                            target = self._safe_archive_extract_path(extract_dir, member.filename)
                            if target is None:
                                continue
                            if member.is_dir():
                                os.makedirs(target, exist_ok=True)
                            else:
                                os.makedirs(os.path.dirname(target), exist_ok=True)
                                with zf.open(member, "r") as src, open(target, "wb") as dst:
                                    dst.write(src.read())
                    report["extracted"].append(extract_dir)
                elif lower.endswith(".tar") or lower.endswith(".tar.gz") or lower.endswith(".tgz") or lower.endswith(".tar.bz2"):
                    os.makedirs(extract_dir, exist_ok=True)
                    with tarfile.open(local_path, "r:*") as tf:
                        for member in tf.getmembers():
                            target = self._safe_archive_extract_path(extract_dir, member.name)
                            if target is None:
                                continue
                            if member.isdir():
                                os.makedirs(target, exist_ok=True)
                            elif member.isfile():
                                os.makedirs(os.path.dirname(target), exist_ok=True)
                                src = tf.extractfile(member)
                                if src is not None:
                                    with open(target, "wb") as dst:
                                        dst.write(src.read())
                    report["extracted"].append(extract_dir)
                elif lower.endswith(".gz") and not lower.endswith(".tar.gz"):
                    out_path = local_path[:-3]
                    with gzip.open(local_path, "rb") as src, open(out_path, "wb") as dst:
                        dst.write(src.read())
                    report["extracted"].append(out_path)
            except Exception as exc:
                report["errors"].append(f"extract failed for {name}: {exc}")
        return report

    def _generate_attachment_text_analysis(self, issue_key):
        issue_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated", "attachments", issue_key))
        if not os.path.isdir(issue_dir):
            return None
        text_ext = {".txt", ".log", ".out", ".err", ".trace", ".trc", ".csv", ".json", ".xml", ".ini", ".cfg"}
        filename_patterns = (
            re.compile(r"^RtpTrcError\.", re.IGNORECASE),
            re.compile(r"^RtpTraceError", re.IGNORECASE),
            re.compile(r"^tsptrace", re.IGNORECASE),
        )
        signal_re = re.compile(r"(error|warn|exception|fail|fatal|panic|trace)", re.IGNORECASE)
        summary = {"issue_key": issue_key, "files": []}
        for dirpath, _, filenames in os.walk(issue_dir):
            for fname in filenames:
                if fname.endswith(".analysis.json"):
                    continue
                fpath = os.path.join(dirpath, fname)
                ext = os.path.splitext(fname)[1].lower()
                if ext not in text_ext and not any(p.search(fname) for p in filename_patterns):
                    continue
                try:
                    if os.path.getsize(fpath) > 1_500_000:
                        continue
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as fp:
                        lines = fp.readlines()
                except Exception:
                    continue
                matches = []
                for i, line in enumerate(lines, 1):
                    if signal_re.search(line):
                        matches.append(f"{i}: {line.strip()[:220]}")
                        if len(matches) >= 12:
                            break
                summary["files"].append(
                    {
                        "file": os.path.relpath(fpath, issue_dir).replace("\\", "/"),
                        "line_count": len(lines),
                        "signal_matches": len(matches),
                        "preview": matches,
                    }
                )
        analysis_path = os.path.join(issue_dir, "attachment_scan.analysis.json")
        with open(analysis_path, "w", encoding="utf-8") as fp:
            json.dump(summary, fp, indent=2, ensure_ascii=False)
        return analysis_path

    def _attachment_keyword_blob(self, issue_key):
        """Concatenate attachment_scan signal previews for issue-specific keywords."""
        issue_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated", "attachments", issue_key))
        path = os.path.join(issue_dir, "attachment_scan.analysis.json")
        if not os.path.isfile(path):
            return ""
        try:
            with open(path, "r", encoding="utf-8") as fp:
                data = json.load(fp)
        except Exception:
            return ""
        chunks = []
        for ent in data.get("files") or []:
            chunks.extend(ent.get("preview") or [])
        return "\n".join(chunks)[:120_000]

    def _collect_issue_code_keywords(
        self, issue_components, summary, description, issue_key=None, jira_comments_blob=""
    ):
        """
        Keywords for repo scanning: Jira summary/description, components, optional attachment text,
        optional Jira comment bodies.
        """
        attachment_blob = self._attachment_keyword_blob(issue_key) if issue_key else ""
        base_keywords = {
            "alarm", "kafka", "opsapi", "cmdexec", "command injection", "sanitize",
            "validation", "icmadmintool", "transition", "assignee", "component",
        }
        merged = f"{summary} {description} {attachment_blob} {jira_comments_blob or ''}"
        for comp in issue_components:
            for token in re.split(r"[^A-Za-z0-9]+", comp):
                token = token.strip()
                if len(token) >= 4:
                    base_keywords.add(token.lower())
        for token in re.split(r"[^A-Za-z0-9]+", merged):
            token = token.strip()
            if len(token) >= 6:
                base_keywords.add(token.lower())
        # Shorter tokens from logs/traces only (identifiers, function names).
        if attachment_blob:
            att_extra = []
            for token in re.split(r"[^A-Za-z0-9]+", attachment_blob):
                t = token.strip().lower()
                if len(t) >= 5 and not t.isdigit():
                    att_extra.append(t)
            att_extra = sorted(set(att_extra), key=len, reverse=True)[:100]
            base_keywords.update(att_extra)
        return sorted(base_keywords)

    def _score_code_keyword_hits(self, hit_words):
        """Prefer distinctive matches over generic boilerplate tokens."""
        s = 0.0
        for kw in hit_words:
            if kw in _CODE_KEYWORD_GENERIC:
                s += 0.35
            else:
                s += 1.0 + min(len(kw), 32) * 0.04
        return s

    def _extract_code_analysis_context(
        self, issue_key, issue_components, summary, description, jira_comments_blob=""
    ):
        keywords = self._collect_issue_code_keywords(
            issue_components,
            summary,
            description,
            issue_key=issue_key,
            jira_comments_blob=jira_comments_blob,
        )

        # Identify likely roots to reduce scan time.
        candidate_roots = []
        for comp in issue_components:
            hints = COMPONENT_PATH_HINTS.get(comp, [])
            for hint in hints:
                path = _component_hint_abspath(hint)
                if os.path.isdir(path) and path not in candidate_roots:
                    candidate_roots.append(path)

        if not candidate_roots:
            # fallback to common source tree
            default_root = os.path.join(REPO_ROOT, "ims_common")
            candidate_roots = [default_root] if os.path.isdir(default_root) else [REPO_ROOT]

        ignore_dirs = {".git", ".cursor", "node_modules", "__pycache__", "Audit&Recovery"}
        scored = []
        for root in candidate_roots:
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames if d not in ignore_dirs]
                for fname in filenames:
                    ext = os.path.splitext(fname)[1].lower()
                    if ext not in CODE_EXTENSIONS:
                        continue
                    fpath = os.path.join(dirpath, fname)
                    try:
                        if os.path.getsize(fpath) > 600_000:
                            continue
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                            text = fh.read()
                    except Exception:
                        continue

                    lower_text = text.lower()
                    hit_words = [kw for kw in keywords if kw in lower_text]
                    score = self._score_code_keyword_hits(hit_words)
                    if score <= 0:
                        continue

                    # collect snippet lines
                    snippets = []
                    lines = text.splitlines()
                    for idx, line in enumerate(lines, 1):
                        low = line.lower()
                        if any(kw in low for kw in hit_words[:12]):
                            snippets.append(f"{idx}: {line[:220]}")
                            if len(snippets) >= 8:
                                break
                    scored.append(
                        {
                            "file": os.path.relpath(fpath, REPO_ROOT).replace("\\", "/"),
                            "score": score,
                            "matched_keywords": hit_words[:20],
                            "snippets": snippets,
                        }
                    )

        scored.sort(key=lambda x: x["score"], reverse=True)
        top = scored[:12]
        return {
            "issue_key": issue_key,
            "scan_roots": [os.path.relpath(p, REPO_ROOT).replace("\\", "/") for p in candidate_roots],
            "keyword_count": len(keywords),
            "keywords": keywords[:80],
            "files_considered": len(scored),
            "top_matches": top,
        }

    def _extract_deep_code_path_proof(
        self, issue_key, issue_components, summary, description, code_context, jira_comments_blob=""
    ):
        """
        Issue-specific deep code path proof:
        - Primary: snippets from code_analysis_context.top_matches (keywords = summary + description +
          attachment previews + components).
        - Secondary: execution/admin pattern lines only in those top-matching files.
        - Fallback: lines matching distinctive issue keywords in source paths that contain those tokens.
        """
        evidence_patterns = [
            ("opsapi_process_ref", re.compile(r"\bopsapi(locald|centrald)\b", re.IGNORECASE)),
            ("icm_admin_tool_ref", re.compile(r"IcmAdminTool\.pl", re.IGNORECASE)),
            ("shell_system_call", re.compile(r"\bsystem\s*\(", re.IGNORECASE)),
            ("shell_exec_call", re.compile(r"\bexec\s*\(", re.IGNORECASE)),
            ("perl_backtick_exec", re.compile(r"`[^`]+`")),
            ("dynamic_eval_dispatch", re.compile(r"\beval\s*\(", re.IGNORECASE)),
            ("cmdexec_ref", re.compile(r"\bCmdExec\b", re.IGNORECASE)),
        ]

        candidate_roots = []
        for comp in issue_components:
            for hint in COMPONENT_PATH_HINTS.get(comp, []):
                path = _component_hint_abspath(hint)
                if os.path.isdir(path) and path not in candidate_roots:
                    candidate_roots.append(path)
        default_root = os.path.join(REPO_ROOT, "ims_common")
        if os.path.isdir(default_root) and default_root not in candidate_roots:
            candidate_roots.append(default_root)
        if not candidate_roots:
            candidate_roots = [REPO_ROOT]

        proof_points = []
        seen_line = set()

        def add_point(rel, line, tag, snippet):
            key = (rel, line)
            if key in seen_line:
                return
            seen_line.add(key)
            proof_points.append(
                {"file": rel, "line": line, "tag": tag, "snippet": (snippet or "")[:240]}
            )

        top_matches = list(code_context.get("top_matches") or [])
        snippet_line_re = re.compile(r"^(\d+):\s*(.*)$")

        for match in top_matches[:16]:
            rel = match.get("file") or ""
            if not rel:
                continue
            for snip in (match.get("snippets") or [])[:6]:
                m = snippet_line_re.match(snip.strip())
                if not m:
                    continue
                ln = int(m.group(1))
                body = m.group(2).strip()
                add_point(rel, ln, "issue_keyword_match", body)

        enriched_files = set()
        for match in top_matches[:8]:
            rel = match.get("file") or ""
            if not rel or rel in enriched_files:
                continue
            enriched_files.add(rel)
            fpath = os.path.join(REPO_ROOT, rel.replace("/", os.sep))
            if not os.path.isfile(fpath):
                continue
            try:
                if os.path.getsize(fpath) > 900_000:
                    continue
                with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                    lines = fh.read().splitlines()
            except Exception:
                continue
            added = 0
            for ln, line in enumerate(lines, 1):
                for tag, patt in evidence_patterns:
                    if patt.search(line):
                        add_point(rel, ln, tag, line)
                        added += 1
                        break
                if added >= 3:
                    break

        if len(proof_points) < 6:
            keywords = self._collect_issue_code_keywords(
                issue_components,
                summary,
                description,
                issue_key=issue_key,
                jira_comments_blob=jira_comments_blob,
            )
            sig = sorted({k for k in keywords if len(k) >= 8}, key=len, reverse=True)[:12]
            if not sig:
                sig = sorted({k for k in keywords if len(k) >= 6}, key=len, reverse=True)[:15]
            ignore_dirs = {".git", ".cursor", "node_modules", "__pycache__", "Audit&Recovery", "build"}

            def _enough():
                return len(proof_points) >= 40

            for root in candidate_roots:
                if _enough():
                    break
                for dirpath, dirnames, filenames in os.walk(root):
                    if _enough():
                        break
                    dirnames[:] = [d for d in dirnames if d not in ignore_dirs]
                    for fname in filenames:
                        if _enough():
                            break
                        ext = os.path.splitext(fname)[1].lower()
                        if ext not in CODE_EXTENSIONS:
                            continue
                        fpath = os.path.join(dirpath, fname)
                        rel = os.path.relpath(fpath, REPO_ROOT).replace("\\", "/")
                        rel_l = rel.lower()
                        if not any(s in rel_l for s in sig):
                            continue
                        try:
                            if os.path.getsize(fpath) > 600_000:
                                continue
                            with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                                lines = fh.read().splitlines()
                        except Exception:
                            continue
                        per = 0
                        for ln, line in enumerate(lines, 1):
                            low = line.lower()
                            if not any(s in low for s in sig):
                                continue
                            add_point(rel, ln, "issue_text_match", line)
                            per += 1
                            if per >= 4:
                                break

        proof_points = proof_points[:60]
        tags = {p["tag"] for p in proof_points}
        likely_command_path = (
            ("opsapi_process_ref" in tags or "cmdexec_ref" in tags)
            and ("icm_admin_tool_ref" in tags)
            and ("shell_system_call" in tags or "perl_backtick_exec" in tags or "shell_exec_call" in tags)
        )
        return {
            "issue_key": issue_key,
            "proof_source": "code_analysis_top_matches_and_issue_keywords",
            "scan_roots": [os.path.relpath(p, REPO_ROOT).replace("\\", "/") for p in candidate_roots],
            "matched_files_count": len({p["file"] for p in proof_points}),
            "likely_command_path_chain_detected": bool(likely_command_path),
            "proof_points": proof_points,
        }

    def _default_ai_result_path(self, issue_key):
        out_dir = self._analysis_output_dir()
        return os.path.join(out_dir, f"{issue_key}_ai_result.json")

    def _default_bundle_path(self, issue_key):
        out_dir = self._analysis_output_dir()
        return os.path.join(out_dir, f"{issue_key}_analysis_bundle.json")

    def _legacy_ai_result_path(self, issue_key):
        out_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated"))
        return os.path.join(out_dir, f"{issue_key}_ai_result.json")

    def _legacy_bundle_path(self, issue_key):
        out_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated"))
        return os.path.join(out_dir, f"{issue_key}_analysis_bundle.json")

    def _analysis_output_dir(self):
        out_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated", ANALYSIS_OUTPUT_SUBDIR))
        os.makedirs(out_dir, exist_ok=True)
        return out_dir

    def _resolve_ai_result_path(self, issue_key):
        primary = self._default_ai_result_path(issue_key)
        if os.path.isfile(primary):
            return primary
        legacy = self._legacy_ai_result_path(issue_key)
        if os.path.isfile(legacy):
            return legacy
        return None

    def _resolve_bundle_path(self, issue_key):
        primary = self._default_bundle_path(issue_key)
        if os.path.isfile(primary):
            return primary
        legacy = self._legacy_bundle_path(issue_key)
        if os.path.isfile(legacy):
            return legacy
        return None

    def _is_ai_result_stale(self, issue_key):
        result_path = self._resolve_ai_result_path(issue_key)
        bundle_path = self._resolve_bundle_path(issue_key)
        if not result_path or not bundle_path:
            return False
        try:
            return os.path.getmtime(result_path) < os.path.getmtime(bundle_path)
        except OSError:
            return False

    def _bundle_regeneration_needed(self, issue, bundle_path):
        if not os.path.isfile(bundle_path):
            return True, "bundle_missing"
        try:
            with open(bundle_path, "r", encoding="utf-8") as fp:
                existing = json.load(fp)
        except Exception:
            return True, "bundle_unreadable"

        bundle_generated_at = parse_jira_datetime(existing.get("generated_at"))
        jira_updated_at = parse_jira_datetime(getattr(issue.fields, "updated", None))
        if bundle_generated_at is None:
            return True, "bundle_missing_generated_at"
        if jira_updated_at and jira_updated_at > bundle_generated_at:
            return True, "jira_updated_after_bundle"

        current_attachments = sorted(str(getattr(a, "filename", "") or "") for a in (getattr(issue.fields, "attachment", []) or []))
        existing_manifest = existing.get("attachment_manifest", [])
        if isinstance(existing_manifest, list) and existing_manifest:
            existing_attachments = sorted(str(item.get("filename", "") if isinstance(item, dict) else item or "") for item in existing_manifest)
            if current_attachments != existing_attachments:
                return True, "attachments_changed"
        elif current_attachments:
            # Older bundles without manifest: regenerate once for accurate comparison basis.
            return True, "legacy_bundle_without_attachment_manifest"

        try:
            cur_sig = self._issue_links_key_signature(issue)
            ex_sig = str(existing.get("issue_link_keys_signature") or "")
            if ex_sig and cur_sig != ex_sig:
                return True, "issue_links_changed"
        except Exception:
            pass

        return False, "up_to_date"

    def _parse_issue_link_endpoints(self, issue_key, link):
        """Identify the *other* issue and the relation phrase from this issue's perspective."""
        lt = getattr(link, "type", None)
        type_name = getattr(lt, "name", "") or ""
        inward_desc = (getattr(lt, "inward", "") or "").strip()
        outward_desc = (getattr(lt, "outward", "") or "").strip()
        oi = getattr(link, "outwardIssue", None)
        ii = getattr(link, "inwardIssue", None)
        ok = getattr(oi, "key", None) if oi else None
        ik = getattr(ii, "key", None) if ii else None
        if ok == issue_key:
            other = ii
            relation_from_this = outward_desc or type_name
        elif ik == issue_key:
            other = oi
            relation_from_this = inward_desc or type_name
        else:
            other = oi or ii
            relation_from_this = type_name
        if not other or not getattr(other, "key", None):
            return None
        return {
            "linked_key": other.key,
            "relation_label": (relation_from_this or type_name or "linked").strip(),
            "type_name": type_name.strip(),
        }

    def _issue_links_key_signature(self, issue):
        raw = getattr(issue.fields, "issuelinks", None) or []
        keys = []
        for link in raw:
            p = self._parse_issue_link_endpoints(issue.key, link)
            if p:
                keys.append(p["linked_key"])
        return "|".join(sorted(keys))

    def _fetch_linked_issue_snapshot(self, linked_key):
        """Minimal fields for link analysis (status / resolution)."""
        try:
            li = self.jira.issue(linked_key, fields="summary,status,resolution")
        except Exception as exc:
            return None, str(exc)
        fields = li.fields
        st = getattr(fields.status, "name", "") if getattr(fields, "status", None) else ""
        res = getattr(fields.resolution, "name", "") if getattr(fields, "resolution", None) else ""
        summ = getattr(fields, "summary", "") or ""
        return {
            "issue_key": linked_key,
            "summary": summ,
            "status": st,
            "resolution": res,
            "jira_url": f"{JIRA_SERVER}/browse/{linked_key}",
        }, None

    def _snapshot_from_issue_resource(self, issue):
        """Build the same dict as _fetch_linked_issue_snapshot from a search result Issue."""
        lk = issue.key
        fields = issue.fields
        st = getattr(fields.status, "name", "") if getattr(fields, "status", None) else ""
        res = getattr(fields.resolution, "name", "") if getattr(fields, "resolution", None) else ""
        summ = getattr(fields, "summary", "") or ""
        return {
            "issue_key": lk,
            "summary": summ,
            "status": st,
            "resolution": res,
            "jira_url": f"{JIRA_SERVER}/browse/{lk}",
        }

    def _fetch_linked_issues_batch(self, keys):
        """
        Load many linked issues in one (or a few) JQL search calls instead of N REST GETs.
        Avoids GUI freezes when navigating issues with many Issue Links.
        """
        out = {}
        if not keys:
            return out
        keys = list(dict.fromkeys(keys))
        chunk_size = 45
        for i in range(0, len(keys), chunk_size):
            chunk = keys[i : i + chunk_size]
            jql = "key in (" + ",".join(chunk) + ")"
            try:
                issues = self.jira.search_issues(jql, maxResults=len(chunk), fields="summary,status,resolution")
                for issue in issues:
                    out[issue.key] = self._snapshot_from_issue_resource(issue)
            except Exception:
                for k in chunk:
                    if k not in out:
                        snap, _err = self._fetch_linked_issue_snapshot(k)
                        if snap:
                            out[k] = snap
        return out

    def _terminal_resolution_or_status(self, status_name, resolution_name):
        res = (resolution_name or "").strip()
        if res and res.lower() not in ("unresolved", "none", ""):
            return True
        s = (status_name or "").strip().lower()
        return s in ("closed", "resolved", "done")

    def _link_suggests_review_against_other(self, type_name, relation_label, linked_snap):
        """Heuristic: duplicate / clone / blocks / relates when other side is done."""
        tl = f"{type_name} {relation_label}".lower()
        other_done = self._terminal_resolution_or_status(linked_snap.get("status"), linked_snap.get("resolution"))
        if "duplicat" in tl and other_done:
            return (
                True,
                "Linked issue appears resolved; confirm whether this ticket should be closed or linked as duplicate.",
            )
        if "clone" in tl and other_done:
            return (
                True,
                "Cloned / related issue is in a terminal state; verify scope overlap and remaining work on this ticket.",
            )
        if "block" in tl and other_done:
            return (
                True,
                "A linked blocker/blocked issue is resolved; re-check if this ticket is unblocked or obsolete.",
            )
        if other_done:
            return (
                True,
                "Linked issue is resolved or closed; verify whether this ticket is still needed or should be updated.",
            )
        return False, None

    def compute_issue_links_analysis(self, issue):
        """
        Build structured Issue Links analysis for bundles and the Data Analysis "Issue links (Jira)" pane.
        Loads linked issues via batched JQL (key in (...)) to avoid blocking the GUI thread.
        """
        issue_key = issue.key
        raw_links = getattr(issue.fields, "issuelinks", None) or []
        if not raw_links:
            return {
                "issue_link_keys_signature": "",
                "issue_links_raw_count": 0,
                "linked_issues": [],
                "summary_lines": [],
                "recommended_actions": [],
                "jira_section_text": "No Issue Links on this Jira (issuelinks field empty).",
            }

        parsed_rows = []
        unique_keys = []
        seen = set()
        for link in raw_links:
            parsed = self._parse_issue_link_endpoints(issue_key, link)
            if not parsed:
                continue
            parsed_rows.append(parsed)
            lk = parsed["linked_key"]
            if lk not in seen:
                seen.add(lk)
                unique_keys.append(lk)

        snapshots = self._fetch_linked_issues_batch(unique_keys)

        linked_issues = []
        summary_lines = []
        recommended_actions = []
        seen_hints = set()

        for parsed in parsed_rows:
            lk = parsed["linked_key"]
            snap = snapshots.get(lk)
            err = None
            if snap is None:
                snap, err = self._fetch_linked_issue_snapshot(lk)
                if snap:
                    snapshots[lk] = snap
            if err:
                entry = {
                    "link_type": parsed["type_name"],
                    "relation_from_this_issue": parsed["relation_label"],
                    "linked_issue_key": lk,
                    "fetch_error": err,
                }
                linked_issues.append(entry)
                summary_lines.append(f"{lk}: could not load linked issue ({err})")
                continue

            suggest, hint = self._link_suggests_review_against_other(
                parsed["type_name"],
                parsed["relation_label"],
                snap,
            )
            res_disp = snap.get("resolution") or "(unresolved)"
            st_disp = snap.get("status") or "?"
            line = (
                f"{lk} [{parsed['relation_label']}]: {st_disp} / {res_disp} — {snap.get('summary', '')[:120]}"
            )
            summary_lines.append(line)

            entry = {
                "link_type": parsed["type_name"],
                "relation_from_this_issue": parsed["relation_label"],
                "linked_issue_key": lk,
                "linked_summary": snap.get("summary", ""),
                "linked_status": snap.get("status", ""),
                "linked_resolution": snap.get("resolution") or "",
                "linked_jira_url": snap.get("jira_url", ""),
                "linked_issue_terminal": self._terminal_resolution_or_status(
                    snap.get("status", ""),
                    snap.get("resolution", ""),
                ),
                "suggest_review": bool(suggest),
                "analysis_note": hint,
            }
            linked_issues.append(entry)
            if hint and hint not in seen_hints:
                seen_hints.add(hint)
                recommended_actions.append(f"Issue links: {hint} (see {lk}).")

        jira_lines = [
            f"Issue Links ({len(parsed_rows)} link(s), {len(unique_keys)} unique key(s)):",
            "",
        ]
        jira_lines.extend(summary_lines if summary_lines else ["(no linked keys parsed)"])
        jira_lines.extend(["", "Recommended checks:"])
        if recommended_actions:
            for a in recommended_actions:
                jira_lines.append(f"- {a}")
        else:
            jira_lines.append("- No automatic duplicate/resolve hint; review links manually in Jira.")

        return {
            "issue_link_keys_signature": self._issue_links_key_signature(issue),
            "issue_links_raw_count": len(raw_links),
            "linked_issues": linked_issues,
            "summary_lines": summary_lines,
            "recommended_actions": recommended_actions,
            "jira_section_text": "\n".join(jira_lines),
        }

    def _generate_analysis_bundle(self, issue_key, notify=True, force=False):
        try:
            issue = self.jira.issue(issue_key, expand="changelog")
            comments = self.jira.comments(issue)
        except Exception as exc:
            if notify:
                messagebox.showerror("Bundle Error", f"Failed to fetch full issue data: {exc}")
                return None
            raise

        out_path = self._default_bundle_path(issue_key)
        if not force:
            needs_regen, reason = self._bundle_regeneration_needed(issue, out_path)
            if not needs_regen:
                if notify:
                    messagebox.showinfo("Bundle Skipped", f"Existing bundle is up to date ({reason}).\n{out_path}")
                    self._offer_copy_bundle_path(out_path, title="Copy bundle path")
                return None

        attachment_download_report = self._download_and_extract_attachments(issue, issue_key)
        attachment_analysis_file = self._generate_attachment_text_analysis(issue_key)
        attachment_summary = self._extract_attachment_summaries(issue_key)
        if attachment_analysis_file and attachment_analysis_file not in attachment_summary["analysis_files"]:
            attachment_summary["analysis_files"].append(attachment_analysis_file)

        fields = issue.fields
        issue_components = [c.name for c in (fields.components or [])]
        rr_assignee = resolve_assignee_from_fields(fields.assignee if fields.assignee else None)
        data_flags_info = self._compute_data_analysis_flags(issue, comments, rr_assignee)
        comments_blob = "\n".join((c.body or "") for c in comments)[:80_000]
        code_context = self._extract_code_analysis_context(
            issue.key,
            issue_components,
            fields.summary or "",
            fields.description or "",
            jira_comments_blob=comments_blob,
        )
        deep_code_proof = self._extract_deep_code_path_proof(
            issue.key,
            issue_components,
            fields.summary or "",
            fields.description or "",
            code_context,
            jira_comments_blob=comments_blob,
        )
        issue_links_payload = self.compute_issue_links_analysis(issue)
        bundle = {
            "issue_key": issue.key,
            "issue_link_keys_signature": issue_links_payload.get("issue_link_keys_signature", ""),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "jira_url": f"{JIRA_SERVER}/browse/{issue.key}",
            "summary": fields.summary or "",
            "status": getattr(fields.status, "name", ""),
            "priority": getattr(fields.priority, "name", "") if fields.priority else "",
            "assignee": jira_user_display_name(fields.assignee, unassigned="") if fields.assignee else "",
            "reporter": jira_user_display_name(fields.reporter, unassigned="") if fields.reporter else "",
            "components": issue_components,
            "labels": list(fields.labels or []),
            "fix_versions": [v.name for v in (fields.fixVersions or [])],
            "jira_updated_at": getattr(fields, "updated", None),
            "description": fields.description or "",
            "attachment_manifest": [
                {
                    "filename": str(getattr(a, "filename", "") or ""),
                    "created": str(getattr(a, "created", "") or ""),
                    "size": getattr(a, "size", None),
                }
                for a in (getattr(fields, "attachment", []) or [])
            ],
            "comments": [
                {
                    "author": getattr(c.author, "displayName", ""),
                    "created": str(getattr(c, "created", ""))[:19],
                    "body": c.body or "",
                }
                for c in comments
            ],
            "changelog": [],
            "attachment_download_report": attachment_download_report,
            "attachment_summary": attachment_summary,
            "data_analysis_flags": data_flags_info,
            "code_analysis_context": code_context,
            "deep_code_path_proof": deep_code_proof,
            "issue_links_analysis": issue_links_payload,
            "analysis_request": {
                "tasks": [
                    "validate issue behavior against available evidence",
                    "analyze relevant code snippets and highlight matching/contradicting behavior",
                    "provide deep code-path proof points for execution flow and input handling",
                    "review Jira Issue Links: fetch linked keys, compare status/resolution, state if this ticket may be resolved/duplicated by another issue",
                    "suggest assignee from R&R team if needed",
                    "suggest component updates",
                    "propose status transition if appropriate",
                    "draft jira comment text",
                ],
                "output_schema": {
                    "data_analysis": {
                        "assignee": "string|null",
                        "state": "string|null",
                        "suggested_components": ["string"],
                        "apply_updates": {
                            "update_assignee": "boolean",
                            "update_state": "boolean",
                            "update_suggested_components": "boolean"
                        }
                    },
                    "technical_analysis": {
                        "category": "security|functional",
                        "security_subtype": "cve|eol|other|null",
                        "evidence_availability": "fully_available|partially_available|not_available",
                        "affected_components": ["string"],
                        "verdict": "issue_confirmed|not_an_issue|inconclusive",
                        "comment": "string",
                        "code_path_proof": [
                            "string"
                        ],
                        "proposes_code_change": "boolean",
                        "recommend_assign_back_to_reporter": "boolean",
                        "recommended_state": "string|null",
                        "evidence": ["string"]
                    },
                    "current_vs_proposed_changes": {
                        "current_code": "string",
                        "proposed_code": "string"
                    }
                },
            },
        }

        if hasattr(issue, "changelog"):
            for h in issue.changelog.histories:
                for item in h.items:
                    bundle["changelog"].append(
                        {
                            "author": getattr(h.author, "displayName", ""),
                            "created": str(getattr(h, "created", ""))[:19],
                            "field": getattr(item, "field", ""),
                            "from": getattr(item, "fromString", None),
                            "to": getattr(item, "toString", None),
                        }
                    )

        out_dir = self._analysis_output_dir()
        out_path = os.path.join(out_dir, f"{issue_key}_analysis_bundle.json")
        with open(out_path, "w", encoding="utf-8") as fp:
            json.dump(bundle, fp, indent=2, ensure_ascii=False)
        if notify:
            messagebox.showinfo(
                "Bundle Generated",
                f"Analysis bundle saved:\n{out_path}\n\nUse this file with Cursor analysis, then load AI result JSON.",
            )
            self._offer_copy_bundle_path(out_path, title="Copy bundle path")
            self._prompt_cursor_ai_regeneration_if_needed(issue_key, out_path)
        return out_path

    def _load_ai_result_json(self, issue_key):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        path = self._resolve_ai_result_path(issue_key)
        if not path:
            preferred = self._default_ai_result_path(issue_key)
            messagebox.showwarning(
                "AI Result",
                f"Default AI result file not found:\n{preferred}\n\nGenerate or place the issue AI result in this path.",
            )
            return
        try:
            stale = self._is_ai_result_stale(issue_key)
            if stale and not messagebox.askyesno(
                "AI Result May Be Stale",
                "AI result appears older than the current analysis bundle.\nLoad it anyway?",
            ):
                return
            with open(path, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            tab["last_ai_data"] = data
            self.ai_result_index[issue_key] = normalize_analysis_payload(data)
            self._apply_ai_data(issue_key, data, silent=True)
            self._update_issue_ai_status_all_trees(issue_key, "stale" if stale else "loaded")
            messagebox.showinfo("AI Result Loaded", f"Loaded and applied:\n{path}")
        except Exception as exc:
            self._update_issue_ai_status_all_trees(issue_key, "invalid")
            messagebox.showerror("Load AI Result Failed", str(exc))

    def _auto_load_ai_result(self, issue_key, silent=False):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return False
        path = self._resolve_ai_result_path(issue_key)
        if not path:
            return False
        try:
            stale = self._is_ai_result_stale(issue_key)
            with open(path, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            tab["last_ai_data"] = data
            self.ai_result_index[issue_key] = normalize_analysis_payload(data)
            self._apply_ai_data(issue_key, data, silent=True)
            self._update_issue_ai_status_all_trees(issue_key, "stale" if stale else "loaded")
            if not silent:
                suffix = "\n\nNote: AI result is older than the latest analysis bundle." if stale else ""
                messagebox.showinfo("AI Result Loaded", f"Auto-loaded and applied to GUI:\n{path}{suffix}")
            return True
        except Exception as exc:
            self._update_issue_ai_status_all_trees(issue_key, "invalid")
            if not silent:
                messagebox.showerror("AI Result Auto-load Failed", str(exc))
            return False

    def _apply_ai_data(self, issue_key, data, silent=False):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return {"changed": [], "skipped": ["issue_tab_not_found"]}

        payload = normalize_analysis_payload(data)
        data_analysis = payload.get("data_analysis", {})
        technical_analysis = payload.get("technical_analysis", {})

        changed = []
        skipped = []

        # data_analysis.assignee -> combobox
        suggested_assignee = str(data_analysis.get("assignee", "") or "").strip()
        if suggested_assignee:
            target_idx = -1
            for i, v in enumerate(tab["assign_box"]["values"]):
                low = v.lower()
                if suggested_assignee.lower() in low:
                    target_idx = i
                    break
            if target_idx >= 0:
                tab["assign_box"].current(target_idx)
                changed.append("assignee")
            else:
                skipped.append("assignee_not_matched")
        else:
            skipped.append("assignee_empty")

        # data_analysis.suggested_components -> selected component set
        suggested_components = data_analysis.get("suggested_components", [])
        if isinstance(suggested_components, list) and suggested_components:
            tab["selected_components"] = [str(c) for c in suggested_components if str(c).strip()]
            self._update_selected_components_display(tab)
            if tab["selected_components"]:
                changed.append("components")
            else:
                skipped.append("components_empty_after_filter")
        else:
            skipped.append("components_empty")

        # data_analysis.state -> transition combobox
        proposed_transition = str(data_analysis.get("state", "") or "").strip()
        if proposed_transition:
            if proposed_transition in tab["transition_map"]:
                tab["transition_var"].set(proposed_transition)
                changed.append("transition")
            else:
                skipped.append("transition_not_valid_for_current_state")
        else:
            skipped.append("transition_empty")

        # technical_analysis.comment -> comment pane (normalized 5-section Jira format; Section 5 may include issue-link hints)
        comment_draft = str(technical_analysis.get("comment", "") or "").strip()
        verdict_value = str(technical_analysis.get("verdict", "") or "").strip().lower()
        if verdict_value == "issue_confirmed":
            issue_agreed = "Agreed"
        elif verdict_value == "not_an_issue":
            issue_agreed = "Not Agreed"
        else:
            issue_agreed = "Inconclusive"
        rec_lines = build_recommended_action_lines(technical_analysis, data_analysis)
        link_extras = (tab.get("issue_links_analysis") or {}).get("recommended_actions") or []
        if link_extras:
            base = [x for x in rec_lines if x and x != "None specified."]
            for h in link_extras:
                hs = str(h).strip()
                if hs and hs not in base:
                    base.append(hs)
            rec_lines = base if base else ["None specified."]
        structured_comment = format_jira_comment_sections(
            technical_analysis.get("evidence_availability", "partially_available"),
            technical_analysis.get("recommend_assign_back_to_reporter", False),
            issue_agreed,
            comment_draft,
            recommended_action_lines=rec_lines,
        )
        if comment_draft:
            tab["comment_text"].delete("1.0", tk.END)
            tab["comment_text"].insert("1.0", structured_comment)
            changed.append("comment")
        else:
            skipped.append("comment_empty")

        # Apply checkbox defaults from payload.
        apply_updates = data_analysis.get("apply_updates", {}) if isinstance(data_analysis, dict) else {}
        tab["update_assignee_var"].set(bool(apply_updates.get("update_assignee", False)))
        tab["update_state_var"].set(bool(apply_updates.get("update_state", False)))
        tab["update_components_var"].set(bool(apply_updates.get("update_suggested_components", False)))

        self._render_preview(issue_key)
        self._render_ai_analysis(issue_key, payload)
        if not silent:
            messagebox.showinfo(
                "AI Suggestions Applied",
                f"Changed: {', '.join(changed) if changed else '(none)'}\n"
                f"Skipped: {', '.join(skipped) if skipped else '(none)'}",
            )
        return {"changed": changed, "skipped": skipped}

    def _render_ai_analysis(self, issue_key, data=None):
        tab = self.issue_tabs.get(issue_key)
        if not tab:
            return
        if data is None:
            data = tab.get("last_ai_data")
            if not data:
                return

        issue = tab.get("issue")
        payload = normalize_analysis_payload(
            data,
            issue_summary=getattr(issue.fields, "summary", "") if issue else "",
            issue_description=getattr(issue.fields, "description", "") if issue else "",
        )

        data_analysis = payload.get("data_analysis", {})
        technical_analysis = payload.get("technical_analysis", {})
        evidence = technical_analysis.get("evidence", [])
        code_path_proof = technical_analysis.get("code_path_proof", [])
        comment_draft = str(technical_analysis.get("comment", "") or "")

        # Issue links detail lives in Data Analysis pane; link-driven bullets go to Jira comment Section 5 via _apply_ai_data.
        lines = [
            "Rule-based Data Analysis",
            f"- Assignee: {data_analysis.get('assignee') or '(not set)'}",
            f"- State: {data_analysis.get('state') or '(not set)'}",
            f"- Suggested components: {', '.join(data_analysis.get('suggested_components', [])) if data_analysis.get('suggested_components') else '(none)'}",
            (
                "- Apply updates: assignee={0}, state={1}, suggested_components={2}".format(
                    bool(data_analysis.get("apply_updates", {}).get("update_assignee", False)),
                    bool(data_analysis.get("apply_updates", {}).get("update_state", False)),
                    bool(data_analysis.get("apply_updates", {}).get("update_suggested_components", False)),
                )
            ),
            "",
            "Technical Analysis",
            f"- Category: {technical_analysis.get('category', '(not set)')}",
            f"- Security subtype: {technical_analysis.get('security_subtype', '(n/a)')}",
            f"- Evidence availability: {technical_analysis.get('evidence_availability', '(not set)')}",
            f"- Verdict: {technical_analysis.get('verdict', '(not set)')}",
            f"- Proposes code change: {bool(technical_analysis.get('proposes_code_change', False))}",
            f"- Route to platform team: {bool(technical_analysis.get('security_recommendations', {}).get('route_to_platform_team', False))}",
            f"- Recommend component change: {bool(technical_analysis.get('security_recommendations', {}).get('recommend_component_change', False))}",
            "",
            "Evidence:",
        ]
        if isinstance(evidence, list) and evidence:
            for idx, item in enumerate(evidence[:8], 1):
                lines.append(f"{idx}. {item}")
        else:
            lines.append("(none)")
        lines.extend(["", f"Comment draft length: {len(comment_draft)} characters"])

        # Current vs proposed section visibility:
        # show only for functional + issue_confirmed + proposes_code_change.
        category = str(technical_analysis.get("category", "") or "").lower()
        verdict = str(technical_analysis.get("verdict", "") or "").lower()
        code_change = bool(technical_analysis.get("proposes_code_change", False))
        show_cvspc = category == "functional" and verdict == "issue_confirmed" and code_change
        cv_outer = tab.get("cvspc_collapsible_outer")
        comment_outer = tab.get("comment_collapsible_outer")
        if cv_outer is not None:
            if show_cvspc:
                if comment_outer is not None:
                    cv_outer.pack(fill=tk.BOTH, expand=False, before=comment_outer)
                else:
                    cv_outer.pack(fill=tk.BOTH, expand=False)
            else:
                cv_outer.pack_forget()

        w = tab["ai_analysis_text"]
        w.delete("1.0", tk.END)
        w.insert("1.0", "\n".join(lines))

        code_lines = []
        if isinstance(code_path_proof, list) and code_path_proof:
            for idx, item in enumerate(code_path_proof[:20], 1):
                code_lines.append(f"{idx}. {item}")
        else:
            code_lines.append("(no deep code-path proof points provided in AI result)")
        cw = tab.get("code_analysis_text")
        if cw is not None:
            cw.delete("1.0", tk.END)
            cw.insert("1.0", "\n".join(code_lines))

    def _refresh_release_tabs(self):
        self._load_release_tree(self.tree_257, JQL_257_MP2)
        self._load_release_tree(self.tree_267, JQL_267)

    def _default_comment_template(self, issue, rr_components_on_issue, policy_text):
        return format_jira_comment_sections(
            "partially_available",
            False,
            "Inconclusive",
            "Update technical analysis based on Description, logs and code.",
            recommended_action_lines=[
                "Review rule-based Data Analysis flags above.",
                "Stage assignee, state, and component updates only after verification.",
            ],
        )

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = RRWorkflowGUI()
    app.run()

