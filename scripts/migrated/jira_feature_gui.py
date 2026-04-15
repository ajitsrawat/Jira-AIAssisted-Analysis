#!/usr/bin/env python3
"""
GUI to find Epics, User Stories (UST), and Issues for any feature by keyword.
Uses jira_query_script for Jira connection and Excel export.
Run: python jira_feature_gui.py
"""

import os
import sys
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter import font as tkfont

# Ensure we can import the Jira script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from jira_query_script import (
        get_credentials,
        run_feature_story,
        export_to_excel_feature_story,
    )
    from jira import JIRA
except ImportError as e:
    print(f"Import error: {e}. Install: pip install jira openpyxl", file=sys.stderr)
    sys.exit(1)


def safe(s, max_len=80):
    """Safe string for display."""
    if not s:
        return ""
    return str(s).encode("ascii", errors="replace").decode("ascii")[:max_len]


class JiraFeatureGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Jira Feature: Epics, UST & Issues")
        self.root.minsize(700, 500)
        self.root.geometry("900x600")

        self.jira = None
        self.last_epics = []
        self.last_stories_by_epic = {}

        self.last_issues = []
        self.last_feature_name = ""
        self.search_running = False
        self.jira_base_url = (os.environ.get("JIRA_SERVER", "https://jiradc2.ext.net.nokia.com/") or "").rstrip("/")

        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self.root, padding="8 8 8 8")
        top.pack(fill=tk.X)

        ttk.Label(top, text="Feature keyword:").pack(side=tk.LEFT, padx=(0, 4))
        self.keyword_var = tk.StringVar(value="VTAP")
        self.keyword_entry = ttk.Entry(top, textvariable=self.keyword_var, width=20)
        self.keyword_entry.pack(side=tk.LEFT, padx=(0, 8))

        self.search_btn = ttk.Button(top, text="Search", command=self._on_search)
        self.search_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.export_btn = ttk.Button(top, text="Export to Excel...", command=self._on_export, state=tk.DISABLED)
        self.export_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.include_merge_links_var = tk.BooleanVar(value=True)  # default on so merge links appear (was working in earlier iterations)
        cb = ttk.Checkbutton(top, text="Include merge links (slower)", variable=self.include_merge_links_var)
        cb.pack(side=tk.LEFT, padx=(0, 8))

        self.status_var = tk.StringVar(value="Enter keyword and click Search.")
        ttk.Label(top, textvariable=self.status_var).pack(side=tk.LEFT, padx=(16, 0))

        hint = tk.Label(
            self.root,
            text="Click the Key column to open the issue in Jira",
            font=("TkDefaultFont", 12, "bold"),
            fg="#1a237e",
        )
        hint.pack(anchor=tk.W, padx=8, pady=(6, 2))

        # Notebook with 3 tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        # Tab 1: Epics
        frame_epics = ttk.Frame(self.notebook, padding="4 4 4 4")
        self.notebook.add(frame_epics, text="Epics")
        self._add_table(frame_epics, ("Key", "Issue Type", "Status", "Summary", "Updated"), "epics")

        # Tab 2: UST (User Stories)
        frame_ust = ttk.Frame(self.notebook, padding="4 4 4 4")
        self.notebook.add(frame_ust, text="UST")
        self._add_table(frame_ust, ("Key", "Issue Type", "Status", "Summary", "Updated", "Epic"), "ust")

        # Tab 3: Issues
        frame_issues = ttk.Frame(self.notebook, padding="4 4 4 4")
        self.notebook.add(frame_issues, text="Issues")
        self._add_table(frame_issues, ("Key", "Status", "Summary", "Updated"), "issues")

        self.keyword_entry.focus()

    def _add_table(self, parent, columns, name):
        """Scrollable table: only Key column is blue underlined link; other cells are plain text."""
        container = ttk.Frame(parent)
        container.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(container, highlightthickness=0)
        vsb = ttk.Scrollbar(container, orient=tk.VERTICAL, command=canvas.yview)
        hsb = ttk.Scrollbar(container, orient=tk.HORIZONTAL, command=canvas.xview)
        table_frame = ttk.Frame(canvas)
        table_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=table_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        for c, col in enumerate(columns):
            text = "Key (click to open)" if (c == 0 and columns[0] == "Key") else col
            lbl = ttk.Label(table_frame, text=text, font=("TkDefaultFont", 9, "bold"))
            lbl.grid(row=0, column=c, sticky=tk.W, padx=4, pady=2)
        summary_col = 3 if "Summary" in columns else 2
        if summary_col < len(columns):
            table_frame.columnconfigure(summary_col, weight=1)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        hsb.pack(side=tk.BOTTOM, fill=tk.X)
        setattr(self, f"_table_frame_{name}", table_frame)
        setattr(self, f"_table_columns_{name}", columns)
        setattr(self, f"_table_canvas_{name}", canvas)
        if not hasattr(self, "_link_font"):
            self._link_font = tkfont.Font(family="TkDefaultFont", size=9, underline=True)

    def _add_treeview(self, parent, columns, name):
        tree = ttk.Treeview(parent, columns=columns, show="headings", height=15, selectmode="browse")
        vsb = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=120, minwidth=80)
        tree.column("Summary", width=350)
        if columns[0] == "Key":
            tree.heading("Key", text="Key (click to open)")
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        hsb.pack(side=tk.BOTTOM, fill=tk.X)
        tree.bind("<Button-1>", self._on_click_row)
        setattr(self, f"_tree_{name}", tree)

    def _on_search(self):
        keyword = self.keyword_var.get().strip() or "VTAP"
        if self.search_running:
            self.status_var.set("Search already in progress...")
            return
        self.search_running = True
        self.search_btn.config(state=tk.DISABLED)
        self.export_btn.config(state=tk.DISABLED)
        self.status_var.set("Connecting to Jira...")
        self._clear_trees()

        def run():
            try:
                user, token = get_credentials()
                server = os.environ.get("JIRA_SERVER", "https://jiradc2.ext.net.nokia.com/")
                jira = JIRA(server=server, token_auth=token)
                self.root.after(0, lambda: self.status_var.set(f"Searching for '{keyword}' (Epics, UST, Issues)..."))
                epics, stories_by_epic, issues = run_feature_story(jira, keyword)
                self.root.after(0, lambda: self._show_results(jira, keyword, epics, stories_by_epic, issues))
            except Exception as e:
                self.root.after(0, lambda: self._show_error(str(e)))
            finally:
                self.root.after(0, self._search_done)

        threading.Thread(target=run, daemon=True).start()

    def _on_click_row(self, event):
        """Open the issue in browser only when clicking the Key column (single click)."""
        widget = event.widget
        col = widget.identify_column(event.x)
        if col != "#1":
            return
        sel = widget.selection()
        if not sel:
            return
        item = sel[0]
        values = widget.item(item, "values")
        if not values:
            return
        key = str(values[0]).strip()
        if not key or "-" not in key:
            return
        url = f"{self.jira_base_url}/browse/{key}"
        webbrowser.open(url)

    def _add_table_row(self, table_frame, columns, values, row_index, base_url):
        """Add one data row: Key cell = hyperlink style and clickable; others = plain text."""
        key_val = str(values[0]).strip() if values else ""
        url = f"{base_url}/browse/{key_val}" if key_val and "-" in key_val else None
        for c, val in enumerate(values):
            text = safe(str(val), 200)
            if c == 0 and url:
                lbl = tk.Label(
                    table_frame,
                    text=text,
                    fg="blue",
                    font=self._link_font,
                    cursor="hand2",
                    anchor=tk.W,
                )
                lbl.grid(row=row_index, column=c, sticky=tk.W, padx=4, pady=1)
                lbl.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))
            else:
                lbl = ttk.Label(table_frame, text=text, anchor=tk.W)
                lbl.grid(row=row_index, column=c, sticky=tk.W, padx=4, pady=1)

    def _clear_trees(self):
        for name in ("epics", "ust", "issues"):
            frame = getattr(self, f"_table_frame_{name}", None)
            if frame:
                for child in frame.winfo_children():
                    child.destroy()

    def _show_results(self, jira, keyword, epics, stories_by_epic, issues):
        self.jira = jira
        self.last_epics = epics
        self.last_stories_by_epic = stories_by_epic
        self.last_issues = issues
        self.last_feature_name = keyword

        def add_header(frame, columns):
            for c, col in enumerate(columns):
                text = "Key (click to open)" if (c == 0 and columns[0] == "Key") else col
                ttk.Label(frame, text=text, font=("TkDefaultFont", 9, "bold")).grid(row=0, column=c, sticky=tk.W, padx=4, pady=2)

        # Epics
        frame_epics = self._table_frame_epics
        cols_epics = self._table_columns_epics
        add_header(frame_epics, cols_epics)
        for r, epic in enumerate(epics):
            status = getattr(epic.fields, "status", None)
            status_name = (status.name if status else "") or ""
            summary = (epic.fields.summary or "")[:200]
            updated = getattr(epic.fields, "updated", None)
            updated_str = updated[:10] if updated else ""
            itype = getattr(epic.fields, "issuetype", None)
            type_name = (itype.name if itype else "") or ""
            self._add_table_row(frame_epics, cols_epics, (epic.key, type_name, status_name, safe(summary, 200), updated_str), r + 1, self.jira_base_url)

        # UST
        frame_ust = self._table_frame_ust
        cols_ust = self._table_columns_ust
        add_header(frame_ust, cols_ust)
        row = 1
        for epic in epics:
            for story in stories_by_epic.get(epic.key, []):
                status = getattr(story.fields, "status", None)
                status_name = (status.name if status else "") or ""
                summary = (story.fields.summary or "")[:200]
                updated = getattr(story.fields, "updated", None)
                updated_str = updated[:10] if updated else ""
                itype = getattr(story.fields, "issuetype", None)
                type_name = (itype.name if itype else "") or ""
                self._add_table_row(frame_ust, cols_ust, (story.key, type_name, status_name, safe(summary, 200), updated_str, epic.key), row, self.jira_base_url)
                row += 1

        # Issues
        frame_issues = self._table_frame_issues
        cols_issues = self._table_columns_issues
        add_header(frame_issues, cols_issues)
        for r, issue in enumerate(issues):
            status = getattr(issue.fields, "status", None)
            status_name = (status.name if status else "") or ""
            summary = (issue.fields.summary or "")[:200]
            updated = getattr(issue.fields, "updated", None)
            updated_str = updated[:10] if updated else ""
            self._add_table_row(frame_issues, cols_issues, (issue.key, status_name, safe(summary, 200), updated_str), r + 1, self.jira_base_url)

        num_ust = sum(len(v) for v in stories_by_epic.values())
        self.status_var.set(f"Found: {len(epics)} Epics, {num_ust} UST, {len(issues)} Issues for '{keyword}'")
        self.export_btn.config(state=tk.NORMAL)

    def _show_error(self, msg):
        messagebox.showerror("Error", msg)
        self.status_var.set("Error: " + msg[:60] + "...")

    def _search_done(self):
        self.search_running = False
        self.search_btn.config(state=tk.NORMAL)

    def _on_export(self):
        if not self.last_epics and not self.last_issues:
            messagebox.showinfo("Export", "Run a search first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
            initialfile=f"jira_{self.last_feature_name}_feature.xlsx",
            initialdir=os.getcwd(),
        )
        if not path:
            return
        self.root.update_idletasks()  # ensure checkbox state is applied before reading
        fetch_merge_links = self.include_merge_links_var.get()
        self.status_var.set("Exporting to Excel..." + (" (fetching merge links, may take 2-3 min)" if fetch_merge_links else ""))
        self.export_btn.config(state=tk.DISABLED)

        def run():
            try:
                export_to_excel_feature_story(
                    self.last_epics,
                    self.last_stories_by_epic,
                    self.last_issues,
                    path,
                    self.jira,
                    self.last_feature_name,
                    fetch_merge_links=fetch_merge_links,
                )
                self.root.after(0, lambda: self._export_done(path))
            except Exception as e:
                self.root.after(0, lambda: self._export_error(path, str(e)))

        threading.Thread(target=run, daemon=True).start()

    def _export_done(self, path):
        self.export_btn.config(state=tk.NORMAL)
        self.status_var.set(f"Saved: {os.path.basename(path)}")
        messagebox.showinfo("Export", f"Excel saved to:\n{path}")

    def _export_error(self, path, msg):
        self.export_btn.config(state=tk.NORMAL)
        self.status_var.set("Export failed.")
        messagebox.showerror("Export Error", msg)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = JiraFeatureGUI()
    app.run()
