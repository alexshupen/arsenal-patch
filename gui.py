"""Arsenal Patch GUI. Start with: python gui.py  (or double-click ArsenalPatch.bat)

Same steps as arsenal_patch.py, plus a list where you can untick items you do not want and
rebuild the patch without running Workbench again.
"""
import json
import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import arsenal_patch as ap

ON, OFF = "\u2611", "\u2610"  # ballot boxes used as checkboxes in the item list


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Arsenal Patch")
        self.geometry("1100x760")
        self.minsize(900, 600)

        self.settings = ap.load_settings()
        self.env = ap.detect_environment(self.settings)

        self.sessions = []
        self.rows = []           # result.json rows
        self.excluded = set()    # prefab paths
        self.busy = False
        self.messages = queue.Queue()

        self._build()
        self.check_paths()
        self.reload_sessions()
        self.check_config()
        self.load_result()
        self.after(100, self._pump)

    # --------------------------------------------------------------------------------------------
    def _build(self):
        pad = {"padx": 6, "pady": 3}

        paths = ttk.LabelFrame(self, text="1. Folders (found automatically; a red line needs fixing)")
        paths.pack(fill="x", **pad)
        self.path_vars, self.path_marks = {}, {}
        labels = {"workbench": "Workbench program", "game_addons": "Game 'addons' folder",
                  "game_logs": "Game logs folder", "wb_profile": "Workbench profile folder"}
        for row, key in enumerate(ap.USER_PATHS):
            self.path_vars[key] = tk.StringVar(value=self.env.get(key) or "")
            self.path_marks[key] = self._path_row(paths, row, labels[key], self.path_vars[key],
                                                  file=(key == "workbench"), on_pick=self.check_paths)
        ttk.Button(paths, text="Check paths", command=self.check_paths).grid(row=0, column=4, rowspan=2, padx=4)
        ttk.Button(paths, text="Auto-detect", command=self.redetect).grid(row=2, column=4, rowspan=2, padx=4)

        src = ttk.LabelFrame(self, text="2. Server mod list: pick where it comes from")
        src.pack(fill="x", **pad)
        self.var_source = tk.StringVar(value=self.settings.get("source", "log"))
        ttk.Radiobutton(src, text="Server's config.json (for server owners)", value="config",
                        variable=self.var_source).grid(row=0, column=0, sticky="w", padx=4)
        self.var_config = tk.StringVar(value=self.settings.get("server_config", ""))
        ttk.Entry(src, textvariable=self.var_config).grid(row=0, column=1, sticky="we", pady=2)
        ttk.Button(src, text="...", width=3, command=self.pick_config).grid(row=0, column=2, padx=4)
        ttk.Label(src, text="    Extra mods folder (optional)").grid(row=1, column=0, sticky="w", padx=4)
        self.var_modsdir = tk.StringVar(value=self.settings.get("mods_dir", ""))
        ttk.Entry(src, textvariable=self.var_modsdir).grid(row=1, column=1, sticky="we", pady=2)
        ttk.Button(src, text="...", width=3, command=self.pick_modsdir).grid(row=1, column=2, padx=4)
        self.var_config_info = tk.StringVar()
        self.lbl_config_info = tk.Label(src, textvariable=self.var_config_info, anchor="w")
        self.lbl_config_info.grid(row=2, column=1, sticky="w")
        ttk.Radiobutton(src, text="Game log (you joined the server)", value="log",
                        variable=self.var_source).grid(row=3, column=0, sticky="w", padx=4)
        self.var_session = tk.StringVar()
        self.cmb_session = ttk.Combobox(src, textvariable=self.var_session, state="readonly")
        self.cmb_session.grid(row=3, column=1, sticky="we", pady=4)
        ttk.Button(src, text="Refresh", command=self.reload_sessions).grid(row=3, column=2, padx=4)
        src.columnconfigure(1, weight=1)

        out = ttk.LabelFrame(self, text="3. Patch addon")
        out.pack(fill="x", **pad)
        self.var_title = tk.StringVar(value=self.settings.get("title", "Arsenal Patch"))
        self.var_id = tk.StringVar(value=self.settings.get("id", "ArsenalPatch"))
        default_out = os.path.join(os.path.dirname(self.env["wb_profile"]), "addons", self.var_id.get())
        self.var_out = tk.StringVar(value=self.settings.get("out", default_out))
        ttk.Label(out, text="Title").grid(row=0, column=0, sticky="w", padx=4)
        ttk.Entry(out, textvariable=self.var_title, width=30).grid(row=0, column=1, sticky="w")
        ttk.Label(out, text="ID (letters/digits)").grid(row=0, column=2, sticky="w", padx=(12, 4))
        ttk.Entry(out, textvariable=self.var_id, width=24).grid(row=0, column=3, sticky="w")
        self._path_row(out, 1, "Output folder", self.var_out, colspan=3)

        bar = ttk.Frame(self)
        bar.pack(fill="x", **pad)
        self.btn_gen = ttk.Button(bar, text="Generate (runs Workbench, 1-2 min)", command=self.on_generate)
        self.btn_gen.pack(side="left")
        self.btn_rebuild = ttk.Button(bar, text="Rebuild with my exclusions", command=self.on_rebuild)
        self.btn_rebuild.pack(side="left", padx=6)
        ttk.Button(bar, text="Open patch folder", command=lambda: self._open(self.var_out.get())).pack(side="left")
        ttk.Button(bar, text="Open reports", command=lambda: self._open(self._report_dir())).pack(side="left", padx=6)
        self.var_status = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.var_status, foreground="#555").pack(side="left", padx=12)

        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, **pad)

        summary = ttk.Frame(tabs)
        tabs.add(summary, text="Before / after")
        self.tree_type = self._table(summary, ("Type", "Before", "Added", "After", "Change"))
        self.tree_mod = self._table(summary, ("Mod", "Before", "Added", "After", "Change"))

        items = ttk.Frame(tabs)
        tabs.add(items, text="Added items (click to include/exclude)")
        top = ttk.Frame(items)
        top.pack(fill="x")
        ttk.Label(top, text="Search").pack(side="left", padx=4)
        self.var_filter = tk.StringVar()
        self.var_filter.trace_add("write", lambda *_: self.fill_items())
        ttk.Entry(top, textvariable=self.var_filter, width=40).pack(side="left")
        ttk.Label(top, text="Mod").pack(side="left", padx=(12, 4))
        self.var_mod = tk.StringVar(value="(all)")
        self.cmb_mod = ttk.Combobox(top, textvariable=self.var_mod, state="readonly", width=34)
        self.cmb_mod.bind("<<ComboboxSelected>>", lambda _: self.fill_items())
        self.cmb_mod.pack(side="left")
        ttk.Button(top, text="Exclude shown", command=lambda: self.set_shown(True)).pack(side="left", padx=(12, 2))
        ttk.Button(top, text="Include shown", command=lambda: self.set_shown(False)).pack(side="left")
        ttk.Button(top, text="Reload pictures", command=self.reload_pictures).pack(side="left", padx=(12, 2))
        self.var_count = tk.StringVar()
        ttk.Label(top, textvariable=self.var_count).pack(side="right", padx=6)

        frame = ttk.Frame(items)
        frame.pack(fill="both", expand=True)
        # Right side: the picture of the selected item (Workbench's Resource Browser thumbnail).
        side = ttk.Frame(frame, width=270)
        side.pack(side="right", fill="y", padx=(6, 0))
        side.pack_propagate(False)
        self.lbl_pic = tk.Label(side, bg="#3a3f44", width=256, height=256)
        self.lbl_pic.pack(pady=(4, 2))
        self.var_pic = tk.StringVar(value="Select an item to see its picture.")
        ttk.Label(side, textvariable=self.var_pic, wraplength=260, justify="left").pack(fill="x")
        self.tree_items = ttk.Treeview(frame, columns=("on", "pic", "mod", "type", "prefab"), show="headings")
        for col, text, width in (("on", "In", 40), ("pic", "Pic", 36), ("mod", "Mod", 200), ("type", "Type", 130),
                                 ("prefab", "Prefab", 520)):
            self.tree_items.heading(col, text=text)
            self.tree_items.column(col, width=width, stretch=(col == "prefab"), anchor="center" if col in ("on", "pic") else "w")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree_items.yview)
        self.tree_items.configure(yscrollcommand=scroll.set)
        self.tree_items.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        # Click the "In" box, double-click a row, or press Space on selected rows.
        self.tree_items.bind("<ButtonRelease-1>", self.on_item_click)
        self.tree_items.bind("<Double-1>", lambda e: self.toggle([self.tree_items.identify_row(e.y)]))
        self.tree_items.bind("<space>", lambda e: self.toggle(self.tree_items.selection()))
        self.tree_items.bind("<<TreeviewSelect>>", lambda _: self.show_picture())
        self.guids, self.pictures, self._pic_image = {}, {}, None

        logf = ttk.Frame(tabs)
        tabs.add(logf, text="Log")
        self.txt_log = tk.Text(logf, height=10, wrap="word")
        self.txt_log.pack(fill="both", expand=True)
        self.tabs = tabs

    def _path_row(self, parent, row, label, var, file=False, colspan=1, on_pick=None):
        """Label, entry, browse button; returns a status label when on_pick is given (path rows)."""
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=2)
        entry = ttk.Entry(parent, textvariable=var, width=100)
        entry.grid(row=row, column=1, columnspan=colspan, sticky="we", pady=2)

        def browse():
            p = filedialog.askopenfilename(filetypes=[("exe", "*.exe")]) if file else filedialog.askdirectory()
            if p:
                var.set(os.path.normpath(p))
                if on_pick:
                    on_pick()

        ttk.Button(parent, text="...", width=3, command=browse).grid(row=row, column=1 + colspan, padx=4)
        parent.columnconfigure(1, weight=1)
        if not on_pick:
            return None
        entry.bind("<FocusOut>", lambda _: on_pick())
        mark = tk.Label(parent, text="", anchor="w")
        mark.grid(row=row, column=3, sticky="w", padx=4)
        return mark

    def _table(self, parent, cols):
        frame = ttk.Frame(parent)
        frame.pack(side="left", fill="both", expand=True, padx=4, pady=4)
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for i, c in enumerate(cols):
            tree.heading(c, text=c)
            tree.column(c, width=220 if i == 0 else 70, anchor="w" if i == 0 else "e", stretch=(i == 0))
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return tree

    # --------------------------------------------------------------------------------------------
    def log(self, text):
        self.messages.put(("log", text))

    def _pump(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "log":
                self.txt_log.insert("end", value + "\n")
                self.txt_log.see("end")
                self.var_status.set(value[:90])
            elif kind == "done":
                self._set_busy(False)
                self.load_result()
                self.tabs.select(0)
            elif kind == "error":
                self._set_busy(False)
                messagebox.showerror("Arsenal Patch", value)
        self.after(150, self._pump)

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.btn_gen.configure(state=state)
        self.btn_rebuild.configure(state=state)

    def _report_dir(self):
        return ap.report_dir(self.env["work_dir"], self.var_id.get().strip() or "ArsenalPatch")

    def _open(self, path):
        if os.path.isdir(path):
            subprocess.Popen(["explorer", os.path.normpath(path)])
        else:
            messagebox.showinfo("Arsenal Patch", "Not there yet:\n" + path)

    def _save_settings(self):
        self.settings.update({"title": self.var_title.get().strip(), "id": self.var_id.get().strip(),
                              "out": self.var_out.get().strip(), "source": self.var_source.get(),
                              "server_config": self.var_config.get().strip(), "mods_dir": self.var_modsdir.get().strip()})
        for key, var in self.path_vars.items():
            self.settings[key] = var.get().strip()
        ap.save_settings(self.settings)

    def check_paths(self):
        """Applies the path fields and marks each one OK or what is wrong. Returns True when all are OK."""
        logs_before = self.env.get("game_logs")
        ap.apply_paths(self.env, {k: v.get() for k, v in self.path_vars.items()})
        all_ok = True
        for key, ok, message in ap.check_environment(self.env):
            mark = self.path_marks.get(key)
            if mark:
                mark.configure(text=("\u2714 " if ok else "\u2716 ") + message, fg="#1a7f37" if ok else "#c0392b")
            all_ok = all_ok and ok
        if self.env.get("game_logs") != logs_before:
            self.reload_sessions()
        return all_ok

    def redetect(self):
        """Forgets the hand-set paths and finds them again."""
        for key in ap.USER_PATHS:
            self.settings.pop(key, None)
        self.env = ap.detect_environment({})
        for key, var in self.path_vars.items():
            var.set(self.env.get(key) or "")
        ap.save_settings(self.settings)
        self.check_paths()
        self.reload_sessions()

    def _check_inputs(self):
        if not self.check_paths():
            messagebox.showerror("Arsenal Patch", "Fix the paths marked in red first (section 1).")
            return False
        pid = self.var_id.get().strip()
        if not pid.isalnum():
            messagebox.showerror("Arsenal Patch", "The ID may only have letters and digits.")
            return False
        if not self.var_title.get().strip() or not self.var_out.get().strip():
            messagebox.showerror("Arsenal Patch", "Set a title and an output folder.")
            return False
        return True

    # --------------------------------------------------------------------------------------------
    def reload_sessions(self):
        self.sessions = ap.list_sessions(self.env["game_logs"])
        labels = [f"[{i}] {s.label()}" for i, s in enumerate(self.sessions)]
        self.cmb_session["values"] = labels
        pick = next((i for i, s in enumerate(self.sessions) if s.server), 0)
        if labels:
            self.cmb_session.current(pick)
        else:
            self.var_session.set("No mod list in the game logs yet: join the server once, then press Refresh.")

    def pick_config(self):
        p = filedialog.askopenfilename(filetypes=[("Server config", "*.json")])
        if p:
            self.var_config.set(os.path.normpath(p))
            self.var_source.set("config")
            self.check_config()

    def pick_modsdir(self):
        p = filedialog.askdirectory()
        if p:
            self.var_modsdir.set(os.path.normpath(p))
            self.check_config()

    def _config_session(self):
        dirs = ap.default_mod_dirs(self.env) + ([self.var_modsdir.get().strip()] if self.var_modsdir.get().strip() else [])
        return ap.session_from_config(self.var_config.get().strip(), dirs)

    def check_config(self):
        """Reads config.json and says how many mods it needs and how many are on this PC."""
        path = self.var_config.get().strip()
        if not path:
            self.var_config_info.set("")
            return None
        try:
            session = self._config_session()
        except (OSError, ValueError) as e:
            self.var_config_info.set("\u2716 Cannot read this file: " + str(e)[:80])
            self.lbl_config_info.configure(fg="#c0392b")
            return None
        missing = [n for n, _, f in session.mods if not f]
        if missing:
            self.var_config_info.set(f"\u2716 {len(session.mods)} mods (with dependencies), {len(missing)} not on this PC: "
                                     + ", ".join(missing[:4]) + ("..." if len(missing) > 4 else ""))
            self.lbl_config_info.configure(fg="#c0392b")
        else:
            self.var_config_info.set(f"\u2714 {len(session.mods)} mods (with dependencies), all found on this PC")
            self.lbl_config_info.configure(fg="#1a7f37")
        return session

    def on_generate(self):
        if self.busy or not self._check_inputs():
            return
        if self.var_source.get() == "config":
            session = self.check_config()
            if not session:
                messagebox.showerror("Arsenal Patch", "Pick the server's config.json in section 2.")
                return
            self._start_generate(session)
            return
        if not self.sessions:
            messagebox.showerror("Arsenal Patch", "No mod list found. Join the server once, then press Refresh.")
            return
        # Read the number from the label: Combobox.current() returns -1 here, because Tk treats the
        # "[N]" in the labels as a pattern, which would silently pick the wrong session.
        try:
            session = self.sessions[int(self.var_session.get().split("]", 1)[0].lstrip("["))]
        except (ValueError, IndexError):
            messagebox.showerror("Arsenal Patch", "Pick a mod list in section 2.")
            return
        if not session.server and not messagebox.askyesno(
                "Arsenal Patch", "This mod list is not from a server join. Use it anyway?"):
            return
        self._start_generate(session)

    def _start_generate(self, session):
        self._save_settings()
        self._set_busy(True)
        self.txt_log.delete("1.0", "end")
        self.tabs.select(2)
        args = (self.env, session, self.var_out.get().strip(), self.var_title.get().strip(), self.var_id.get().strip())
        threading.Thread(target=self._run, args=(ap.generate, args), daemon=True).start()

    def on_rebuild(self):
        if self.busy or not self._check_inputs():
            return
        rdir = self._report_dir()
        if not os.path.isfile(os.path.join(rdir, "session.json")):
            messagebox.showerror("Arsenal Patch", "Run Generate first.")
            return
        self._save_settings()
        self._set_busy(True)
        args = (self.env["work_dir"], ap.load_session(rdir), self.var_out.get().strip(),
                self.var_title.get().strip(), self.var_id.get().strip())
        threading.Thread(target=self._run, args=(ap.build_patch, args), daemon=True).start()

    def _run(self, func, args):
        try:
            func(*args, log=self.log)
            self.messages.put(("done", None))
        except Exception as e:  # shown to the user; the log tab keeps the progress
            self.messages.put(("error", str(e)))

    # --------------------------------------------------------------------------------------------
    def load_result(self):
        path = os.path.join(self._report_dir(), "result.json")
        if not os.path.isfile(path):
            return
        data = json.load(open(path, encoding="utf8"))
        self.rows = data["rows"]
        self.excluded = {r["prefab"] for r in self.rows if r["status"] == "excluded"}
        self.var_status.set(f'{data["title"]}  |  GUID {data["guid"]}  |  {data["out"]}')
        self.fill_summary()
        self.guids = ap.item_guids(self._report_dir())
        self.pictures = ap.thumbnail_index()
        mods = sorted({r["mod"] for r in self.rows if r["status"] != "before"}, key=str.lower)
        self.cmb_mod["values"] = ["(all)"] + mods
        self.fill_items()

    def fill_summary(self):
        by_type, by_mod = ap.summarize(self.rows)

        def put(tree, name, c):
            b, a = c
            change = f"+{a * 100 // b}%" if b else ("new" if a else "")
            tree.insert("", "end", values=(name, b, a, b + a, change))

        for tree in (self.tree_type, self.tree_mod):
            tree.delete(*tree.get_children())
        total = [0, 0]
        for t in ap.MAIN_TYPES:
            put(self.tree_type, t, by_type[t])
            total = [total[0] + by_type[t][0], total[1] + by_type[t][1]]
        put(self.tree_type, "TOTAL (clothing + weapons)", total)
        for t in sorted(t for t in by_type if t not in ap.MAIN_TYPES):
            put(self.tree_type, t, by_type[t])
        for mod in sorted((m for m in by_mod if by_mod[m][1]), key=lambda m: -by_mod[m][1]):
            put(self.tree_mod, mod, by_mod[mod])

    def _shown_rows(self):
        text = self.var_filter.get().strip().lower()
        mod = self.var_mod.get()
        for r in self.rows:
            if r["status"] == "before":
                continue
            if mod != "(all)" and r["mod"] != mod:
                continue
            if text and text not in r["prefab"].lower() and text not in r["type"].lower():
                continue
            yield r

    def fill_items(self):
        tree = self.tree_items
        tree.delete(*tree.get_children())
        shown = 0
        for r in sorted(self._shown_rows(), key=lambda r: (r["mod"].lower(), r["type"], r["prefab"].lower())):
            mark = OFF if r["prefab"] in self.excluded else ON
            pic = "\u25a3" if self.guids.get(r["prefab"]) in self.pictures else ""
            tree.insert("", "end", iid=r["prefab"], values=(mark, pic, r["mod"], r["type"], r["prefab"]))
            shown += 1
        added = [r for r in self.rows if r["status"] != "before"]
        with_pic = sum(1 for r in added if self.guids.get(r["prefab"]) in self.pictures)
        self.var_count.set(f"{shown}/{len(added)} shown, {len(self.excluded)} out, {with_pic} pics")

    def reload_pictures(self):
        self.pictures = ap.thumbnail_index()
        self.fill_items()
        self.show_picture()

    def show_picture(self):
        sel = self.tree_items.selection()
        if not sel:
            return
        prefab = sel[0]
        png = self.pictures.get(self.guids.get(prefab, ""))
        name = prefab.rsplit("/", 1)[-1]
        if not png:
            self._pic_image = None
            self.lbl_pic.configure(image="", text="no picture yet", fg="#cccccc")
            self.var_pic.set(name + "\n\nNo picture yet. Workbench makes one the first time its Resource "
                             "Browser shows the item. See \"Pictures\" in README.md, then press Reload pictures.")
            return
        try:
            self._pic_image = tk.PhotoImage(file=png)
            self.lbl_pic.configure(image=self._pic_image, text="")
        except tk.TclError:
            self._pic_image = None
            self.lbl_pic.configure(image="", text="cannot open picture")
        self.var_pic.set(name)

    def on_item_click(self, event):
        if self.tree_items.identify_region(event.x, event.y) == "cell" and self.tree_items.identify_column(event.x) == "#1":
            self.toggle([self.tree_items.identify_row(event.y)])

    def toggle(self, iids):
        iids = [i for i in iids if i]
        for iid in iids:
            self.excluded.symmetric_difference_update({iid})
            self.tree_items.set(iid, "on", OFF if iid in self.excluded else ON)
        if iids:
            self._write_excludes()

    def set_shown(self, exclude):
        for r in self._shown_rows():
            (self.excluded.add if exclude else self.excluded.discard)(r["prefab"])
        self._write_excludes()
        self.fill_items()

    def _write_excludes(self):
        rdir = self._report_dir()
        os.makedirs(rdir, exist_ok=True)
        with open(os.path.join(rdir, "excludes.txt"), "w", encoding="utf8", newline="\n") as f:
            f.write("# Prefabs left out of the patch (one per line). Press Rebuild to apply.\n")
            f.write("\n".join(sorted(self.excluded)) + "\n")
        total = sum(1 for r in self.rows if r["status"] != "before")
        self.var_count.set(f"excluded {len(self.excluded)} / {total}  (press Rebuild to apply)")


if __name__ == "__main__":
    App().mainloop()
