import ctypes
import tkinter as tk
from tkinter import colorchooser
from ctypes import wintypes

# True per-pixel-alpha Windows mouse crosshair overlay.
# No color-key background is used.
# Tkinter is used only for the control panel.

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
WS_EX_NOACTIVATE = 0x08000000

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
SW_SHOWNOACTIVATE = 4
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010

BI_RGB = 0
DIB_RGB_COLORS = 0


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_long),
        ("y", ctypes.c_long),
    ]


class SIZE(ctypes.Structure):
    _fields_ = [
        ("cx", ctypes.c_long),
        ("cy", ctypes.c_long),
    ]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_byte),
        ("BlendFlags", ctypes.c_byte),
        ("SourceConstantAlpha", ctypes.c_byte),
        ("AlphaFormat", ctypes.c_byte),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


def rgb_tuple(hex_color):
    value = hex_color.lstrip("#")
    return (
        int(value[0:2], 16),
        int(value[2:4], 16),
        int(value[4:6], 16),
    )


class CrosshairOverlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Mouse Crosshair Overlay")
        self.root.geometry("360x430+40+40")
        self.root.resizable(False, False)

        self.color = "#00ff00"
        self.enabled = tk.BooleanVar(value=True)
        self.style = tk.StringVar(value="Plus")
        self.thickness = tk.IntVar(value=2)
        self.full_lines = tk.BooleanVar(value=True)

        self.get_virtual_screen()
        self.create_native_overlay()
        self.create_surface()
        self.build_controls()

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(10, self.tick)

    def get_virtual_screen(self):
        self.vx = user32.GetSystemMetrics(
            SM_XVIRTUALSCREEN
        )
        self.vy = user32.GetSystemMetrics(
            SM_YVIRTUALSCREEN
        )
        self.vw = user32.GetSystemMetrics(
            SM_CXVIRTUALSCREEN
        )
        self.vh = user32.GetSystemMetrics(
            SM_CYVIRTUALSCREEN
        )

    def create_native_overlay(self):
        ex_style = (
            WS_EX_LAYERED |
            WS_EX_TRANSPARENT |
            WS_EX_TOOLWINDOW |
            WS_EX_TOPMOST |
            WS_EX_NOACTIVATE
        )

        self.hwnd = user32.CreateWindowExW(
            ex_style,
            "Static",
            "CrosshairOverlay",
            WS_POPUP,
            self.vx,
            self.vy,
            self.vw,
            self.vh,
            0,
            0,
            kernel32.GetModuleHandleW(None),
            None,
        )

        if not self.hwnd:
            raise ctypes.WinError()

        user32.ShowWindow(
            self.hwnd,
            SW_SHOWNOACTIVATE,
        )

        user32.SetWindowPos(
            self.hwnd,
            HWND_TOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOMOVE |
            SWP_NOSIZE |
            SWP_NOACTIVATE,
        )

    def create_surface(self):
        self.screen_dc = user32.GetDC(0)
        self.mem_dc = gdi32.CreateCompatibleDC(
            self.screen_dc
        )

        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(
            BITMAPINFOHEADER
        )
        bmi.bmiHeader.biWidth = self.vw

        # Negative height creates a top-down DIB.
        bmi.bmiHeader.biHeight = -self.vh
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB

        self.bits = ctypes.c_void_p()

        self.bitmap = gdi32.CreateDIBSection(
            self.mem_dc,
            ctypes.byref(bmi),
            DIB_RGB_COLORS,
            ctypes.byref(self.bits),
            None,
            0,
        )

        if not self.bitmap:
            raise ctypes.WinError()

        self.old_bitmap = gdi32.SelectObject(
            self.mem_dc,
            self.bitmap,
        )

        self.byte_count = self.vw * self.vh * 4

    def clear_surface(self):
        # Alpha 0 everywhere means absolutely no background.
        ctypes.memset(
            self.bits,
            0,
            self.byte_count,
        )

    def plot(self, x, y, color):
        if x < 0 or y < 0:
            return
        if x >= self.vw or y >= self.vh:
            return

        r, g, b = color
        offset = (y * self.vw + x) * 4
        pixel = ctypes.cast(
            self.bits.value + offset,
            ctypes.POINTER(ctypes.c_ubyte),
        )

        # BGRA with full alpha.
        pixel[0] = b
        pixel[1] = g
        pixel[2] = r
        pixel[3] = 255

    def horizontal(self, y, x1, x2, width, color):
        half = width // 2
        start_y = y - half

        for yy in range(start_y, start_y + width):
            if yy < 0 or yy >= self.vh:
                continue

            left = max(0, x1)
            right = min(self.vw - 1, x2)

            for xx in range(left, right + 1):
                self.plot(xx, yy, color)

    def vertical(self, x, y1, y2, width, color):
        half = width // 2
        start_x = x - half

        for xx in range(start_x, start_x + width):
            if xx < 0 or xx >= self.vw:
                continue

            top = max(0, y1)
            bottom = min(self.vh - 1, y2)

            for yy in range(top, bottom + 1):
                self.plot(xx, yy, color)

    def diagonal_line(self, x1, y1, x2, y2,
                      width, color):
        dx = abs(x2 - x1)
        dy = abs(y2 - y1)
        sx = 1 if x1 < x2 else -1
        sy = 1 if y1 < y2 else -1
        error = dx - dy

        while True:
            for ox in range(-(width // 2),
                            width - (width // 2)):
                for oy in range(-(width // 2),
                                width - (width // 2)):
                    self.plot(
                        x1 + ox,
                        y1 + oy,
                        color,
                    )

            if x1 == x2 and y1 == y2:
                break

            e2 = error * 2

            if e2 > -dy:
                error -= dy
                x1 += sx

            if e2 < dx:
                error += dx
                y1 += sy

    def pointer(self):
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return (
            pt.x - self.vx,
            pt.y - self.vy,
        )

    def draw_crosshair(self):
        if not self.enabled.get():
            return

        x, y = self.pointer()
        color = rgb_tuple(self.color)
        width = self.thickness.get()

        if self.full_lines.get():
            distance = max(self.vw, self.vh) * 2
        else:
            distance = 50

        if self.style.get() == "Plus":
            if self.full_lines.get():
                self.horizontal(
                    y, 0, self.vw - 1,
                    width, color,
                )
                self.vertical(
                    x, 0, self.vh - 1,
                    width, color,
                )
            else:
                self.horizontal(
                    y,
                    x - distance,
                    x + distance,
                    width,
                    color,
                )
                self.vertical(
                    x,
                    y - distance,
                    y + distance,
                    width,
                    color,
                )
        else:
            self.diagonal_line(
                x - distance,
                y - distance,
                x + distance,
                y + distance,
                width,
                color,
            )
            self.diagonal_line(
                x - distance,
                y + distance,
                x + distance,
                y - distance,
                width,
                color,
            )

    def present(self):
        dst = POINT(self.vx, self.vy)
        src = POINT(0, 0)
        size = SIZE(self.vw, self.vh)

        blend = BLENDFUNCTION(
            AC_SRC_OVER,
            0,
            255,
            AC_SRC_ALPHA,
        )

        user32.UpdateLayeredWindow(
            self.hwnd,
            self.screen_dc,
            ctypes.byref(dst),
            ctypes.byref(size),
            self.mem_dc,
            ctypes.byref(src),
            0,
            ctypes.byref(blend),
            ULW_ALPHA,
        )

    def tick(self):
        try:
            self.clear_surface()
            self.draw_crosshair()
            self.present()
            self.root.after(10, self.tick)
        except tk.TclError:
            pass

    def choose_color(self):
        result = colorchooser.askcolor(
            color=self.color,
            title="Crosshair color",
        )

        if result[1]:
            self.color = result[1]
            self.swatch.configure(
                bg=self.color
            )

    def build_controls(self):
        tk.Label(
            self.root,
            text="True Alpha Mouse Crosshair",
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=(14, 8))

        tk.Label(
            self.root,
            text="No overlay background is drawn.",
        ).pack(pady=(0, 8))

        tk.Checkbutton(
            self.root,
            text="Enable crosshair",
            variable=self.enabled,
        ).pack(anchor="w", padx=14, pady=4)

        style_box = tk.LabelFrame(
            self.root,
            text="Crosshair style",
        )
        style_box.pack(
            fill="x",
            padx=14,
            pady=6,
        )

        tk.Radiobutton(
            style_box,
            text="Plus  +",
            variable=self.style,
            value="Plus",
        ).pack(anchor="w", padx=8, pady=3)

        tk.Radiobutton(
            style_box,
            text="Diagonal  X",
            variable=self.style,
            value="X",
        ).pack(anchor="w", padx=8, pady=3)

        thick_box = tk.LabelFrame(
            self.root,
            text="Thickness",
        )
        thick_box.pack(
            fill="x",
            padx=14,
            pady=6,
        )

        tk.Radiobutton(
            thick_box,
            text="1 pixel",
            variable=self.thickness,
            value=1,
        ).pack(side="left", padx=8, pady=5)

        tk.Radiobutton(
            thick_box,
            text="2 pixels",
            variable=self.thickness,
            value=2,
        ).pack(side="left", padx=8, pady=5)

        tk.Checkbutton(
            self.root,
            text="Extend lines across all monitors",
            variable=self.full_lines,
        ).pack(anchor="w", padx=14, pady=6)

        row = tk.Frame(self.root)
        row.pack(fill="x", padx=14, pady=8)

        tk.Button(
            row,
            text="Choose line color",
            command=self.choose_color,
        ).pack(side="left")

        self.swatch = tk.Label(
            row,
            text="     ",
            bg=self.color,
            relief="sunken",
        )
        self.swatch.pack(side="left", padx=12)

        info = (
            "All-monitor area: " +
            str(self.vw) + " x " +
            str(self.vh) + "\n" +
            "Virtual origin: " +
            str(self.vx) + ", " +
            str(self.vy)
        )

        tk.Label(
            self.root,
            text=info,
            justify="left",
        ).pack(anchor="w", padx=14, pady=8)

        tk.Button(
            self.root,
            text="Exit",
            width=12,
            command=self.close,
        ).pack(pady=8)

    def close(self):
        if getattr(self, "mem_dc", None):
            gdi32.SelectObject(
                self.mem_dc,
                self.old_bitmap,
            )
            gdi32.DeleteObject(self.bitmap)
            gdi32.DeleteDC(self.mem_dc)
            user32.ReleaseDC(0, self.screen_dc)
            self.mem_dc = None

        if getattr(self, "hwnd", None):
            user32.DestroyWindow(self.hwnd)
            self.hwnd = None

        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    CrosshairOverlay().run()
