import json
import os
import subprocess
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox
from pathlib import Path

APP_NAME = "Desktop Program Overlay"
CONFIG_FILE = Path.home() / ".desktop_program_overlay.json"
TRANSPARENT_COLOR = "#010203"
PANEL_COLOR = "#20242b"
BUTTON_COLOR = "#303640"
TEXT_COLOR = "#ffffff"
ACCENT_COLOR = "#38d878"

MONITOR_DEFAULTTONEAREST = 2


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
    ]



class DesktopProgramOverlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()

        self.programs = []
        self.side = "left"
        self.panel_width = 250
        self.collapsed = False
        self.monitors = []
        self.monitor_index = 0
        self.launcher_alpha = 0.90

        self.load_config()
        self.get_monitors()
        self.create_launcher()
        self.create_manager()
        self.refresh_program_list()

        self.launcher.after(300, self.minimize_manager)

    def load_config(self):
        if not CONFIG_FILE.exists():
            return

        try:
            data = json.loads(
                CONFIG_FILE.read_text(encoding="utf-8")
            )
            self.programs = data.get("programs", [])
            self.side = data.get("side", "left")
            self.panel_width = int(
                data.get("panel_width", 250)
            )
            self.launcher_alpha = float(
                data.get("launcher_alpha", 0.90)
            )
            self.monitor_index = int(
                data.get("monitor_index", 0)
            )
        except Exception:
            self.programs = []
            self.side = "left"
            self.panel_width = 250

    def save_config(self):
        data = {
            "programs": self.programs,
            "side": self.side,
            "panel_width": self.panel_width,
            "launcher_alpha": self.launcher_alpha,
            "monitor_index": self.monitor_index,
        }

        try:
            CONFIG_FILE.write_text(
                json.dumps(data, indent=2),
                encoding="utf-8",
            )
        except Exception as error:
            messagebox.showerror(
                APP_NAME,
                "Could not save the program list.\n\n"
                + str(error),
                parent=self.manager,
            )


    def get_monitors(self):
        self.monitors = []
        user32 = ctypes.windll.user32

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                user32.SetProcessDPIAware()
            except Exception:
                pass

        callback_type = ctypes.WINFUNCTYPE(
            ctypes.c_int,
            wintypes.HMONITOR,
            wintypes.HDC,
            ctypes.POINTER(RECT),
            wintypes.LPARAM,
        )

        def callback(hmonitor, hdc, rect, data):
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(
                hmonitor,
                ctypes.byref(info),
            ):
                work = info.rcWork
                self.monitors.append({
                    "left": work.left,
                    "top": work.top,
                    "right": work.right,
                    "bottom": work.bottom,
                })
            return 1

        proc = callback_type(callback)
        user32.EnumDisplayMonitors(
            0,
            0,
            proc,
            0,
        )

        if not self.monitors:
            self.monitors.append({
                "left": 0,
                "top": 0,
                "right": self.root.winfo_screenwidth(),
                "bottom": self.root.winfo_screenheight(),
            })

        if self.monitor_index >= len(self.monitors):
            self.monitor_index = 0

    def monitor_changed(self, event=None):
        selected = self.monitor_box.current()
        if selected < 0:
            selected = 0
        self.monitor_index = selected
        self.save_config()
        self.position_launcher()

    def apply_transparency(self):
        value = max(0.20, min(1.0, self.launcher_alpha))
        self.launcher_alpha = value
        self.launcher.wm_attributes("-alpha", value)

    def change_transparency(self, value):
        self.launcher_alpha = float(value) / 100.0
        self.apply_transparency()
        self.alpha_value.configure(
            text=str(int(float(value))) + "%"
        )
        self.save_config()

    def save_program_list_as(self):
        path = filedialog.asksaveasfilename(
            parent=self.manager,
            title="Save programs list",
            defaultextension=".json",
            filetypes=[
                ("Program list", "*.json"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        try:
            Path(path).write_text(
                json.dumps({"programs": self.programs}, indent=2),
                encoding="utf-8",
            )
        except Exception as error:
            messagebox.showerror(
                APP_NAME,
                "Could not save the list.\n\n" + str(error),
                parent=self.manager,
            )

    def load_program_list(self):
        path = filedialog.askopenfilename(
            parent=self.manager,
            title="Load programs list",
            filetypes=[
                ("Program list", "*.json"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        try:
            data = json.loads(
                Path(path).read_text(encoding="utf-8")
            )
            programs = data.get("programs", [])
            if not isinstance(programs, list):
                raise ValueError("Invalid programs list")
            self.programs = programs
            self.save_config()
            self.refresh_program_list()
        except Exception as error:
            messagebox.showerror(
                APP_NAME,
                "Could not load the list.\n\n" + str(error),
                parent=self.manager,
            )

    def create_launcher(self):
        self.launcher = tk.Toplevel(self.root)
        self.launcher.title("Desktop Launcher Overlay")
        self.launcher.overrideredirect(True)
        self.launcher.configure(bg=TRANSPARENT_COLOR)

        try:
            self.launcher.wm_attributes(
                "-transparentcolor",
                TRANSPARENT_COLOR,
            )
        except tk.TclError:
            pass

        self.launcher.wm_attributes("-topmost", False)
        self.apply_transparency()

        self.panel = tk.Frame(
            self.launcher,
            bg=PANEL_COLOR,
            bd=0,
            highlightthickness=1,
            highlightbackground="#505865",
        )
        self.panel.pack(
            side="left",
            fill="both",
            expand=True,
        )

        header = tk.Frame(
            self.panel,
            bg=PANEL_COLOR,
        )
        header.pack(fill="x")

        self.title_label = tk.Label(
            header,
            text="PROGRAMS",
            bg=PANEL_COLOR,
            fg=ACCENT_COLOR,
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        )
        self.title_label.pack(
            side="left",
            fill="x",
            expand=True,
            padx=8,
            pady=8,
        )

        self.collapse_button = tk.Button(
            header,
            text="<",
            width=3,
            command=self.toggle_collapse,
            bg=BUTTON_COLOR,
            fg=TEXT_COLOR,
            activebackground="#454d59",
            activeforeground=TEXT_COLOR,
            relief="flat",
            bd=0,
        )
        self.collapse_button.pack(
            side="right",
            padx=4,
            pady=4,
        )

        self.manage_button = tk.Button(
            header,
            text="+",
            width=3,
            command=self.show_manager,
            bg=BUTTON_COLOR,
            fg=TEXT_COLOR,
            activebackground="#454d59",
            activeforeground=TEXT_COLOR,
            relief="flat",
            bd=0,
        )
        self.manage_button.pack(
            side="right",
            padx=1,
            pady=4,
        )

        self.list_holder = tk.Frame(
            self.panel,
            bg=PANEL_COLOR,
        )
        self.list_holder.pack(
            fill="both",
            expand=True,
        )

        self.canvas = tk.Canvas(
            self.list_holder,
            bg=PANEL_COLOR,
            highlightthickness=0,
            bd=0,
        )
        self.scrollbar = tk.Scrollbar(
            self.list_holder,
            orient="vertical",
            command=self.canvas.yview,
        )
        self.canvas.configure(
            yscrollcommand=self.scrollbar.set
        )

        self.scrollbar.pack(
            side="right",
            fill="y",
        )
        self.canvas.pack(
            side="left",
            fill="both",
            expand=True,
        )

        self.button_frame = tk.Frame(
            self.canvas,
            bg=PANEL_COLOR,
        )
        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.button_frame,
            anchor="nw",
        )

        self.button_frame.bind(
            "<Configure>",
            self.update_scroll_region,
        )
        self.canvas.bind(
            "<Configure>",
            self.resize_canvas_window,
        )
        self.canvas.bind_all(
            "<MouseWheel>",
            self.mouse_wheel,
        )

        self.position_launcher()
        self.launcher.deiconify()
        self.launcher.lift()

    def create_manager(self):
        self.manager = tk.Toplevel(self.root)
        self.manager.title("Program Overlay Manager")
        self.manager.geometry("680x605+300+130")
        self.manager.minsize(500, 400)
        self.manager.protocol(
            "WM_DELETE_WINDOW",
            self.minimize_manager,
        )

        title = tk.Label(
            self.manager,
            text="Desktop Program Overlay Manager",
            font=("Segoe UI", 15, "bold"),
        )
        title.pack(pady=(12, 4))

        help_text = (
            "Add programs here. The manager minimizes, "
            "while the clear side launcher stays on the desktop."
        )
        tk.Label(
            self.manager,
            text=help_text,
            wraplength=520,
        ).pack(pady=(0, 10))

        controls = tk.Frame(self.manager)
        controls.pack(fill="x", padx=12)

        tk.Button(
            controls,
            text="Add program",
            command=self.add_program,
        ).pack(side="left", padx=3)

        tk.Button(
            controls,
            text="Remove selected",
            command=self.remove_program,
        ).pack(side="left", padx=3)

        tk.Button(
            controls,
            text="Move up",
            command=lambda: self.move_program(-1),
        ).pack(side="left", padx=3)

        tk.Button(
            controls,
            text="Move down",
            command=lambda: self.move_program(1),
        ).pack(side="left", padx=3)

        tk.Button(
            controls,
            text="Load list",
            command=self.load_program_list,
        ).pack(side="left", padx=3)

        tk.Button(
            controls,
            text="Save list",
            command=self.save_program_list_as,
        ).pack(side="left", padx=3)

        list_area = tk.Frame(self.manager)
        list_area.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=10,
        )

        self.manager_list = tk.Listbox(
            list_area,
            font=("Segoe UI", 10),
        )
        manager_scroll = tk.Scrollbar(
            list_area,
            orient="vertical",
            command=self.manager_list.yview,
        )
        self.manager_list.configure(
            yscrollcommand=manager_scroll.set
        )
        manager_scroll.pack(side="right", fill="y")
        self.manager_list.pack(
            side="left",
            fill="both",
            expand=True,
        )
        self.manager_list.bind(
            "<Double-Button-1>",
            lambda event: self.launch_manager_selection(),
        )

        monitor_frame = tk.LabelFrame(
            self.manager,
            text="Monitor",
        )
        monitor_frame.pack(
            fill="x",
            padx=12,
            pady=(0, 8),
        )

        from tkinter import ttk
        monitor_names = [
            "Monitor " + str(i + 1)
            for i in range(len(self.monitors))
        ]
        self.monitor_box = ttk.Combobox(
            monitor_frame,
            values=monitor_names,
            state="readonly",
        )
        self.monitor_box.current(self.monitor_index)
        self.monitor_box.pack(
            fill="x",
            padx=8,
            pady=6,
        )
        self.monitor_box.bind(
            "<<ComboboxSelected>>",
            self.monitor_changed,
        )

        options = tk.LabelFrame(
            self.manager,
            text="Launcher position",
        )
        options.pack(fill="x", padx=12, pady=(0, 8))

        self.side_variable = tk.StringVar(
            value=self.side
        )

        tk.Radiobutton(
            options,
            text="Left side",
            variable=self.side_variable,
            value="left",
            command=self.change_side,
        ).pack(side="left", padx=10, pady=6)

        tk.Radiobutton(
            options,
            text="Right side",
            variable=self.side_variable,
            value="right",
            command=self.change_side,
        ).pack(side="left", padx=10, pady=6)

        transparency = tk.LabelFrame(
            self.manager,
            text="Launcher transparency",
        )
        transparency.pack(
            fill="x",
            padx=12,
            pady=(0, 8),
        )

        alpha_scale = tk.Scale(
            transparency,
            from_=20,
            to=100,
            orient="horizontal",
            showvalue=False,
            command=self.change_transparency,
        )
        alpha_scale.set(int(self.launcher_alpha * 100))
        alpha_scale.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(8, 4),
            pady=5,
        )

        self.alpha_value = tk.Label(
            transparency,
            text=str(int(self.launcher_alpha * 100)) + "%",
            width=5,
        )
        self.alpha_value.pack(
            side="right",
            padx=(4, 8),
        )

        bottom = tk.Frame(self.manager)
        bottom.pack(fill="x", padx=12, pady=(0, 12))

        tk.Button(
            bottom,
            text="Minimize manager",
            command=self.minimize_manager,
        ).pack(side="left")

        tk.Button(
            bottom,
            text="Exit overlay",
            command=self.close,
        ).pack(side="right")

    def position_launcher(self):
        monitor = self.monitors[self.monitor_index]
        left = monitor["left"]
        top = monitor["top"]
        right = monitor["right"]
        bottom = monitor["bottom"]
        height = bottom - top

        if self.collapsed:
            width = 42
        else:
            width = self.panel_width

        if self.side == "right":
            x = right - width
            self.collapse_button.configure(text=">")
        else:
            x = left
            self.collapse_button.configure(text="<")

        x_text = ("+" if x >= 0 else "") + str(x)
        y_text = ("+" if top >= 0 else "") + str(top)

        self.launcher.geometry(
            str(width)
            + "x"
            + str(height)
            + x_text
            + y_text
        )

    def update_scroll_region(self, event=None):
        self.canvas.configure(
            scrollregion=self.canvas.bbox("all")
        )

    def resize_canvas_window(self, event):
        self.canvas.itemconfigure(
            self.canvas_window,
            width=event.width,
        )

    def mouse_wheel(self, event):
        if not self.launcher.winfo_exists():
            return
        self.canvas.yview_scroll(
            int(-1 * (event.delta / 120)),
            "units",
        )

    def refresh_program_list(self):
        for child in self.button_frame.winfo_children():
            child.destroy()

        self.manager_list.delete(0, tk.END)

        if not self.programs:
            tk.Label(
                self.button_frame,
                text="No programs added.\nClick + to add one.",
                bg=PANEL_COLOR,
                fg="#bdc3cc",
                justify="center",
            ).pack(fill="x", padx=8, pady=18)

        for index, program in enumerate(self.programs):
            name = program.get("name", "Program")
            path = program.get("path", "")

            button = tk.Button(
                self.button_frame,
                text=name,
                command=lambda value=path: (
                    self.launch_program(value)
                ),
                bg=BUTTON_COLOR,
                fg=TEXT_COLOR,
                activebackground="#454d59",
                activeforeground=TEXT_COLOR,
                anchor="w",
                relief="flat",
                bd=0,
                padx=10,
                pady=8,
            )
            button.pack(
                fill="x",
                padx=6,
                pady=3,
            )

            self.manager_list.insert(
                tk.END,
                name + "  |  " + path,
            )

        self.update_scroll_region()

    def add_program(self):
        file_types = [
            ("Programs and shortcuts", "*.exe *.com *.bat *.cmd *.lnk"),
            ("Executable programs", "*.exe"),
            ("Windows shortcuts", "*.lnk"),
            ("All files", "*.*"),
        ]

        path = filedialog.askopenfilename(
            parent=self.manager,
            title="Add a program to the overlay",
            filetypes=file_types,
        )

        if not path:
            return

        normalized = os.path.normcase(
            os.path.abspath(path)
        )

        for program in self.programs:
            existing = os.path.normcase(
                os.path.abspath(program.get("path", ""))
            )
            if existing == normalized:
                messagebox.showinfo(
                    APP_NAME,
                    "That program is already in the list.",
                    parent=self.manager,
                )
                return

        name = Path(path).stem
        self.programs.append({
            "name": name,
            "path": path,
        })
        self.save_config()
        self.refresh_program_list()
        self.manager_list.selection_clear(0, tk.END)
        self.manager_list.selection_set(
            len(self.programs) - 1
        )

    def remove_program(self):
        selected = self.manager_list.curselection()
        if not selected:
            return

        index = selected[0]
        del self.programs[index]
        self.save_config()
        self.refresh_program_list()

    def move_program(self, direction):
        selected = self.manager_list.curselection()
        if not selected:
            return

        old_index = selected[0]
        new_index = old_index + direction

        if new_index < 0:
            return
        if new_index >= len(self.programs):
            return

        item = self.programs.pop(old_index)
        self.programs.insert(new_index, item)
        self.save_config()
        self.refresh_program_list()
        self.manager_list.selection_set(new_index)
        self.manager_list.see(new_index)

    def launch_manager_selection(self):
        selected = self.manager_list.curselection()
        if not selected:
            return

        path = self.programs[selected[0]].get(
            "path",
            "",
        )
        self.launch_program(path)

    def launch_program(self, path):
        if not path:
            return

        if not os.path.exists(path):
            messagebox.showerror(
                APP_NAME,
                "The program could not be found:\n\n"
                + path,
                parent=self.manager,
            )
            return

        try:
            os.startfile(path)
        except Exception as error:
            try:
                subprocess.Popen([path])
            except Exception:
                messagebox.showerror(
                    APP_NAME,
                    "The program could not be opened.\n\n"
                    + str(error),
                    parent=self.manager,
                )

    def toggle_collapse(self):
        self.collapsed = not self.collapsed

        if self.collapsed:
            self.title_label.pack_forget()
            self.manage_button.pack_forget()
            self.list_holder.pack_forget()
        else:
            self.title_label.pack(
                side="left",
                fill="x",
                expand=True,
                padx=8,
                pady=8,
                before=self.collapse_button,
            )
            self.manage_button.pack(
                side="right",
                padx=1,
                pady=4,
                before=self.collapse_button,
            )
            self.list_holder.pack(
                fill="both",
                expand=True,
            )

        self.position_launcher()

    def show_manager(self):
        self.manager.deiconify()
        self.manager.state("normal")
        self.manager.lift()
        self.manager.focus_force()

    def minimize_manager(self):
        self.manager.iconify()

    def change_side(self):
        self.side = self.side_variable.get()
        self.save_config()
        self.position_launcher()

    def close(self):
        self.save_config()
        try:
            self.launcher.destroy()
        except tk.TclError:
            pass
        try:
            self.manager.destroy()
        except tk.TclError:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    DesktopProgramOverlay().run()
