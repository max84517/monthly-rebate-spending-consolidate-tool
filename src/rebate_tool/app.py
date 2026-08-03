"""Tkinter GUI for the Monthly Rebate & Spending Consolidate Tool."""

from __future__ import annotations

import datetime as _dt
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .config import Settings
from .processing import consolidate, fiscal_year_for
from .source_scan import SupplierReports, scan_suppliers


class App:
    def __init__(self) -> None:
        self.settings = Settings.load()
        self.suppliers: list[SupplierReports] = []
        self.row_widgets: list[dict] = []
        self.include_vars: list[tk.BooleanVar] = []

        self.root = tk.Tk()
        self.root.title("Monthly Rebate & Spending Consolidate Tool")
        self.root.geometry("860x620")
        self.root.minsize(720, 520)

        self.mode_var = tk.StringVar(value=self.settings.product_mode)

        self._build_mode_section()
        self._build_paths_section()
        self._build_date_section()
        self._build_supplier_section()
        self._build_action_section()
        self._build_log_section()

    # ------------------------------------------------------------------ UI
    def _build_mode_section(self) -> None:
        frame = ttk.Frame(self.root)
        frame.pack(fill="x", padx=12, pady=(8, 0))
        ttk.Radiobutton(
            frame, text="FP/TP", variable=self.mode_var, value="FP/TP",
            style="Toolbutton", command=self._on_mode_changed,
        ).pack(side="right", padx=(2, 0))
        ttk.Radiobutton(
            frame, text="KBD", variable=self.mode_var, value="KBD",
            style="Toolbutton", command=self._on_mode_changed,
        ).pack(side="right", padx=(2, 0))
        ttk.Label(frame, text="Product mode:").pack(side="right", padx=(0, 4))

    def _on_mode_changed(self) -> None:
        self.settings.product_mode = self.mode_var.get()
        self.settings.save()
        # Re-scan automatically if data was already fetched
        source = self.source_var.get().strip()
        if source and self.suppliers:
            self.fetch_data()

    def _build_paths_section(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Paths")
        frame.pack(fill="x", padx=12, pady=(12, 6))
        frame.columnconfigure(1, weight=1)

        self.source_var = tk.StringVar(value=self.settings.source_root)
        self.output_var = tk.StringVar(value=self.settings.output_root)

        ttk.Label(frame, text="Source:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Entry(frame, textvariable=self.source_var).grid(row=0, column=1, sticky="ew", pady=6)
        ttk.Button(frame, text="Browse…", command=self._browse_source).grid(row=0, column=2, padx=8, pady=6)

        ttk.Label(frame, text="Output:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Entry(frame, textvariable=self.output_var).grid(row=1, column=1, sticky="ew", pady=6)
        ttk.Button(frame, text="Browse…", command=self._browse_output).grid(row=1, column=2, padx=8, pady=6)

    def _build_date_section(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Target month")
        frame.pack(fill="x", padx=12, pady=6)

        now = _dt.date.today()
        default_year = self.settings.year or str(now.year)
        default_month = self.settings.month or f"{now.month:02d}"

        self.year_var = tk.StringVar(value=default_year)
        self.month_var = tk.StringVar(value=default_month)
        self.fy_var = tk.StringVar()

        years = [str(y) for y in range(2020, 2036)]
        months = [f"{m:02d}" for m in range(1, 13)]

        ttk.Label(frame, text="Year:").grid(row=0, column=0, sticky="w", padx=8, pady=8)
        year_cb = ttk.Combobox(frame, textvariable=self.year_var, values=years, width=8, state="readonly")
        year_cb.grid(row=0, column=1, padx=(0, 16), pady=8)

        ttk.Label(frame, text="Month:").grid(row=0, column=2, sticky="w", padx=8, pady=8)
        month_cb = ttk.Combobox(frame, textvariable=self.month_var, values=months, width=6, state="readonly")
        month_cb.grid(row=0, column=3, padx=(0, 16), pady=8)

        ttk.Label(frame, text="Fiscal year:").grid(row=0, column=4, sticky="w", padx=8, pady=8)
        ttk.Label(frame, textvariable=self.fy_var, font=("", 10, "bold")).grid(row=0, column=5, sticky="w", pady=8)

        year_cb.bind("<<ComboboxSelected>>", lambda _e: self._update_fy())
        month_cb.bind("<<ComboboxSelected>>", lambda _e: self._update_fy())
        self._update_fy()

    def _build_supplier_section(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Suppliers")
        frame.pack(fill="both", expand=True, padx=12, pady=6)

        bar = ttk.Frame(frame)
        bar.pack(fill="x", padx=8, pady=8)
        ttk.Button(bar, text="Fetch data", command=self.fetch_data).pack(side="left")
        ttk.Button(bar, text="Select all", command=lambda: self._set_all_included(True)).pack(side="left", padx=(12, 0))
        ttk.Button(bar, text="Select none", command=lambda: self._set_all_included(False)).pack(side="left", padx=(6, 0))
        self.summary_var = tk.StringVar(value="No data fetched yet.")
        ttk.Label(bar, textvariable=self.summary_var).pack(side="left", padx=12)

        # Scrollable list of supplier rows.
        canvas = tk.Canvas(frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        self.rows_frame = ttk.Frame(canvas)
        self.rows_frame.bind(
            "<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        self._rows_window = canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        canvas.bind(
            "<Configure>", lambda e: canvas.itemconfigure(self._rows_window, width=e.width)
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        def _on_mousewheel(event: tk.Event) -> None:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        canvas.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        scrollbar.pack(side="right", fill="y", pady=(0, 8))

    def _build_action_section(self) -> None:
        frame = ttk.Frame(self.root)
        frame.pack(fill="x", padx=12, pady=6)
        self.consolidate_btn = ttk.Button(
            frame, text="Consolidate", command=self.consolidate, state="disabled"
        )
        self.consolidate_btn.pack(side="left")
        self.progress = ttk.Progressbar(frame, mode="indeterminate")
        self.progress.pack(side="left", fill="x", expand=True, padx=12)

    def _build_log_section(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Log")
        frame.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        self.log_text = tk.Text(frame, height=8, wrap="word", state="disabled")
        self.log_text.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.log_text.yview)
        sb.pack(side="right", fill="y", pady=8)
        self.log_text.configure(yscrollcommand=sb.set)

    # -------------------------------------------------------------- helpers
    def _update_fy(self) -> None:
        try:
            fy = fiscal_year_for(int(self.year_var.get()), int(self.month_var.get()))
        except (ValueError, TypeError):
            fy = "?"
        self.fy_var.set(fy)

    def log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.root.update_idletasks()

    def _persist_settings(self) -> None:
        self.settings.source_root = self.source_var.get()
        self.settings.output_root = self.output_var.get()
        self.settings.year = self.year_var.get()
        self.settings.month = self.month_var.get()
        self.settings.save()

    def _browse_source(self) -> None:
        path = filedialog.askdirectory(title="Select source folder", initialdir=self.source_var.get() or None)
        if path:
            self.source_var.set(path)
            self._persist_settings()

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title="Select output folder", initialdir=self.output_var.get() or None)
        if path:
            self.output_var.set(path)
            self._persist_settings()

    # --------------------------------------------------------------- actions
    def fetch_data(self) -> None:
        source = self.source_var.get().strip()
        if not source:
            messagebox.showwarning("Source required", "Please choose a source folder first.")
            return
        self._persist_settings()
        try:
            self.suppliers = scan_suppliers(source, mode=self.mode_var.get())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Fetch failed", str(exc))
            return

        self._render_supplier_rows()
        if self.suppliers:
            self._on_selection_changed()
            self.consolidate_btn.configure(state="normal")
            self.log(f"Fetched {len(self.suppliers)} suppliers from {source}")
        else:
            self.summary_var.set("No suppliers with a 'Spending and rebate' folder were found.")
            self.consolidate_btn.configure(state="disabled")
            self.log("No matching supplier folders found.")

    def _render_supplier_rows(self) -> None:
        for child in self.rows_frame.winfo_children():
            child.destroy()
        self.row_widgets = []
        self.include_vars = []

        header = ttk.Frame(self.rows_frame)
        header.pack(fill="x", padx=4, pady=(2, 4))
        ttk.Label(header, text="Include", width=8, font=("", 9, "bold")).pack(side="left")
        ttk.Label(header, text="Supplier", width=16, font=("", 9, "bold")).pack(side="left")
        ttk.Label(header, text="Selected file", font=("", 9, "bold")).pack(side="left", padx=8)

        excluded = set(self.settings.excluded_suppliers)
        for i, sup in enumerate(self.suppliers):
            row = ttk.Frame(self.rows_frame)
            row.pack(fill="x", padx=4, pady=2)

            include_var = tk.BooleanVar(value=sup.supplier not in excluded)
            include_var.trace_add("write", lambda *_a: self._on_selection_changed())
            ttk.Checkbutton(row, variable=include_var, width=6).pack(side="left")
            self.include_vars.append(include_var)

            ttk.Label(row, text=sup.supplier, width=16).pack(side="left")
            ttk.Button(row, text="◀", width=3, command=lambda idx=i: self._nav(idx, "prev")).pack(side="left")
            counter = ttk.Label(row, width=6, anchor="center")
            counter.pack(side="left")
            ttk.Button(row, text="▶", width=3, command=lambda idx=i: self._nav(idx, "next")).pack(side="left")
            name = ttk.Label(row, anchor="w")
            name.pack(side="left", fill="x", expand=True, padx=8)

            self.row_widgets.append({"counter": counter, "name": name})
            self._refresh_row(i)

    def _refresh_row(self, idx: int) -> None:
        sup = self.suppliers[idx]
        widgets = self.row_widgets[idx]
        widgets["counter"].configure(text=f"{sup.index + 1}/{sup.count}")
        current = sup.current
        widgets["name"].configure(text=current.name if current else "(no file)")

    def _nav(self, idx: int, direction: str) -> None:
        sup = self.suppliers[idx]
        if direction == "prev":
            sup.prev()
        else:
            sup.next()
        self._refresh_row(idx)

    def _set_all_included(self, value: bool) -> None:
        for var in self.include_vars:
            var.set(value)

    def _on_selection_changed(self) -> None:
        included = sum(1 for v in self.include_vars if v.get())
        total = len(self.suppliers)
        files = sum(s.count for s in self.suppliers)
        self.summary_var.set(f"{included}/{total} suppliers selected, {files} files found.")
        self._persist_supplier_selection()

    def _persist_supplier_selection(self) -> None:
        self.settings.excluded_suppliers = [
            sup.supplier for sup, var in zip(self.suppliers, self.include_vars) if not var.get()
        ]
        self.settings.save()

    def consolidate(self) -> None:
        if not self.suppliers:
            messagebox.showwarning("No data", "Fetch data before consolidating.")
            return
        output = self.output_var.get().strip()
        if not output:
            messagebox.showwarning("Output required", "Please choose an output folder first.")
            return

        self._persist_settings()
        self._persist_supplier_selection()
        year = int(self.year_var.get())
        month = int(self.month_var.get())
        selected = [
            (s.supplier, s.current)
            for s, inc in zip(self.suppliers, self.include_vars)
            if inc.get() and s.current is not None
        ]
        skipped = [s.supplier for s, inc in zip(self.suppliers, self.include_vars) if not inc.get()]

        if not selected:
            messagebox.showwarning("No suppliers selected", "Check at least one supplier to consolidate.")
            return

        self.consolidate_btn.configure(state="disabled")
        self.progress.start(12)
        self.log("=" * 60)
        if skipped:
            self.log(f"Skipping unchecked suppliers: {', '.join(skipped)}")
        self.log(f"Consolidating {len(selected)} file(s) for {year:04d}_{month:02d} ...")

        thread = threading.Thread(
            target=self._run_consolidate, args=(selected, Path(output), year, month), daemon=True
        )
        thread.start()

    def _run_consolidate(self, selected, output_root, year, month) -> None:
        col_warnings: list[str] = []
        try:
            final_path = consolidate(
                selected, output_root, year, month,
                log=lambda m: self.root.after(0, self.log, m),
                warn=lambda m: col_warnings.append(m),
            )
            self.root.after(0, self._consolidate_done, final_path, None, col_warnings)
        except Exception as exc:  # noqa: BLE001
            self.root.after(0, self._consolidate_done, None, exc, col_warnings)

    def _consolidate_done(self, final_path, error, col_warnings: list[str]) -> None:
        self.progress.stop()
        self.consolidate_btn.configure(state="normal")
        if col_warnings:
            messagebox.showwarning(
                "Missing Columns Detected",
                "\n\n".join(col_warnings),
            )
        if error is not None:
            self.log(f"ERROR: {error}")
            messagebox.showerror("Consolidate failed", str(error))
        else:
            self.log(f"Success: {final_path}")
            messagebox.showinfo("Done", f"Consolidated report written to:\n{final_path}")

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    App().run()


if __name__ == "__main__":
    main()
