"""Local Windows file picker. Reports open in the user's default browser."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from preflight import main as run_tool

TITLE = "Sticker Preflight"
ACCENT = "#943c29"
PROMPT = "Check artwork dimensions and placement counts against a print order."
FIELDS = [
    ("Order · CSV or XLSX", "file", "order.csv"),
    ("Artwork folder", "dir", "artwork"),
    ("Layout CSV · optional", "optional", "layout.csv"),
]
BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def demo_paths(folder=BASE / "examples"):
    def resolve(x):
        return str(folder / x) if x else ""
    return [[resolve(x) for x in sample] if isinstance(sample, list) else resolve(sample)
            for _, _, sample in FIELDS]


def arguments(f, html):
    return [f[0], f[1], "--html", html] + (["--layout", f[2]] if f[2] else [])


def generate(data, parent):
    """Use a fresh output folder, including on repeated runs."""
    if not parent.is_dir():
        raise ValueError("Choose an existing folder for the report.")
    output = Path(tempfile.mkdtemp(prefix="sticker-preflight-", dir=parent))
    html = output / "index.html"
    capture = io.StringIO()
    with redirect_stderr(capture), redirect_stdout(capture):
        try:
            status = run_tool(arguments(data, str(html)))
        except SystemExit as exc:
            status = exc.code
    if status not in (0, 1) or not html.is_file():
        raise ValueError(capture.getvalue().strip()[-1500:] or "No report was produced.")
    return html, status


class App:
    def __init__(self, root):
        self.root = root
        self.queue = queue.Queue()
        self.values = []
        self.multiple = {}
        self.busy = False
        self.last = None
        root.title(TITLE)
        root.minsize(630, 405)
        root.configure(background="#f3f5f7")
        root.protocol("WM_DELETE_WINDOW", self.close)
        font = "Segoe UI"
        banner = tk.Frame(root, bg=ACCENT, padx=25, pady=17)
        banner.pack(fill="x")
        tk.Label(banner, text=TITLE, fg="white", font=(font, 20, "bold"), bg=ACCENT).pack(anchor="w")
        tk.Label(banner, text=PROMPT, fg="#e1edf6", font=(font, 10), wraplength=560,
                 justify="left", bg=ACCENT).pack(anchor="w", pady=(4, 0))
        form = tk.Frame(root, bg="#f3f5f7", padx=25, pady=16)
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)
        self.controls = []
        for i, (caption, kind, _) in enumerate(FIELDS + [("Save report inside", "output", "")]):
            var = tk.StringVar()
            self.values.append(var)
            tk.Label(form, text=caption, font=(font, 10), bg="#f3f5f7", fg="#243443").grid(
                row=i, column=0, sticky="w", padx=(0, 12))
            entry = ttk.Entry(form, textvariable=var, font=(font, 10), width=36)
            entry.grid(row=i, column=1, sticky="ew", pady=7, ipady=4)
            if kind == "many":
                entry.configure(state="readonly")
            control = ttk.Button(form, text="Browse…", command=lambda i=i, k=kind: self.browse(i, k))
            control.grid(row=i, column=2, padx=(10, 0), ipady=3)
            self.controls.append((entry, control, kind))
        self.values[-1].set(str(Path.home()))
        row = tk.Frame(form, bg="#f3f5f7")
        row.grid(row=len(FIELDS) + 1, column=0, columnspan=3, sticky="ew", pady=(16, 10))
        self.sample = ttk.Button(row, text="Load example", command=self.example)
        self.sample.pack(side="left", ipady=4)
        self.open = ttk.Button(row, text="Show folder", state="disabled", command=self.folder)
        self.open.pack(side="left", padx=8, ipady=4)
        self.go = tk.Button(row, text="Create report", command=self.start, bg=ACCENT,
                            fg="white", font=(font, 10, "bold"), padx=18, pady=6,
                            relief="flat", activebackground="#325b76", activeforeground="white")
        self.go.pack(side="right")
        self.status = tk.StringVar(value="Each run creates a new folder. Your inputs stay on this computer.")
        tk.Label(form, textvariable=self.status, fg="#354958", bg="#f3f5f7", font=(font, 10),
                 wraplength=560, justify="left").grid(row=len(FIELDS) + 2, column=0, columnspan=3, sticky="w")

    def browse(self, i, kind):
        if kind in ("dir", "output"):
            value = filedialog.askdirectory(mustexist=True)
        elif kind == "many":
            value = filedialog.askopenfilenames()
        else:
            value = filedialog.askopenfilename()
        if value:
            self.fill(i, value)

    def fill(self, i, path):
        if isinstance(path, (tuple, list)):
            self.multiple[i] = list(path)
            path = f"{len(path)} files selected"
        self.values[i].set(path)

    def example(self):
        for i, path in enumerate(demo_paths()):
            self.fill(i, path)
        self.status.set("Example inputs loaded. Choose a destination and create the report.")

    def selected(self):
        inputs = [self.multiple.get(i, v.get().strip().strip('"'))
                  for i, v in enumerate(self.values[:-1])]
        for (caption, kind, _), value in zip(FIELDS, inputs):
            if not value and kind != "optional":
                raise ValueError("Please select " + caption.lower() + ".")
        return inputs, Path(self.values[-1].get().strip().strip('"'))

    def start(self):
        if self.busy:
            return
        try:
            if not self.values[-1].get().strip():
                raise ValueError("Choose a destination first.")
            values = self.selected()
        except ValueError as exc:
            messagebox.showwarning(TITLE, str(exc))
            return
        self.busy = True
        self.set_editable(False)
        self.status.set("Working locally… This can take a while for large folders.")
        threading.Thread(target=self.worker, args=values, daemon=True).start()
        self.root.after(120, self.poll)

    def set_editable(self, ready):
        state = "normal" if ready else "disabled"
        for entry, button, kind in self.controls:
            entry.configure(state="readonly" if ready and kind == "many" else state)
            button.configure(state=state)
        self.go.configure(state=state)
        self.sample.configure(state=state)
        self.open.configure(state="normal" if ready and self.last else "disabled")

    def worker(self, inputs, parent):
        try:
            self.queue.put(generate(inputs, parent))
        except Exception as exc:
            self.queue.put(exc)

    def poll(self):
        try:
            result = self.queue.get_nowait()
        except queue.Empty:
            self.root.after(120, self.poll)
            return
        self.busy = False
        if isinstance(result, Exception):
            self.set_editable(True)
            self.status.set("Report could not be completed. Check the files and try again.")
            messagebox.showerror(TITLE, str(result))
            return
        self.last, status = result
        self.set_editable(True)
        prefix = "Review the flagged items. " if status else "Report ready. "
        self.status.set(prefix + str(self.last))
        try:
            os.startfile(str(self.last))
        except OSError:
            self.status.set("Use Show folder to open index.html in your browser.")

    def folder(self):
        if self.last:
            os.startfile(str(self.last.parent))

    def close(self):
        if not self.busy:
            self.root.destroy()
        else:
            self.status.set("Please wait for the current report to finish before closing.")


if __name__ == "__main__":
    window = tk.Tk()
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        window.withdraw()
        view = App(window)
        view.example()
        view.values[-1].set(sys.argv[2])
        window.update()
        report, _ = generate(*view.selected())
        window.destroy()
        assert report.stat().st_size > 100
    else:
        App(window)
        window.mainloop()
