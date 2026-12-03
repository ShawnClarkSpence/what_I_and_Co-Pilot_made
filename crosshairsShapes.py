import ctypes
import math
import tkinter as tk
from tkinter import colorchooser
from ctypes import wintypes

# True per-pixel-alpha Windows mouse overlay.
# Each shape contains both a + and an X.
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
        self.root.title("Mouse Shape Overlay")
        self.root.geometry("430x675+40+40")
        self.root.resizable(False, False)

        self.color = "#00ff00"
        self.enabled = tk.BooleanVar(value=True)
        self.style = tk.StringVar(value="Square")
        self.shape_size = tk.IntVar(value=100)
        self.thickness = tk.IntVar(value=2)
        self.crosshair = tk.StringVar(value="Plus")

        self.get_virtual_screen()
        self.create_native_overlay()
        self.create_surface()
        self.build_controls()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close,
        )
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
            WS_EX_LAYERED
            | WS_EX_TRANSPARENT
            | WS_EX_TOOLWINDOW
            | WS_EX_TOPMOST
            | WS_EX_NOACTIVATE
        )

        self.hwnd = user32.CreateWindowExW(
            ex_style,
            "Static",
            "MouseShapeOverlay",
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
            SWP_NOMOVE
            | SWP_NOSIZE
            | SWP_NOACTIVATE,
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

        pixel[0] = b
        pixel[1] = g
        pixel[2] = r
        pixel[3] = 255

    def line(self, x1, y1, x2, y2, width, color):
        dx = abs(x2 - x1)
        dy = abs(y2 - y1)
        sx = 1 if x1 < x2 else -1
        sy = 1 if y1 < y2 else -1
        error = dx - dy
        low = -(width // 2)
        high = width - (width // 2)

        while True:
            for ox in range(low, high):
                for oy in range(low, high):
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

    def polygon_points(self, x, y, size, sides):
        radius = size / 2.0
        angle0 = -math.pi / 2.0
        points = []

        for index in range(sides):
            angle = (
                angle0
                + 2.0 * math.pi * index / sides
            )
            px = round(x + radius * math.cos(angle))
            py = round(y + radius * math.sin(angle))
            points.append((px, py))

        return points

    def draw_polygon(self, points, width, color):
        count = len(points)

        for index in range(count):
            x1, y1 = points[index]
            x2, y2 = points[(index + 1) % count]
            self.line(
                x1, y1,
                x2, y2,
                width, color,
            )

    def draw_circle(self, x, y, size, width, color):
        radius = size // 2
        steps = max(72, radius * 4)
        previous = None

        for index in range(steps + 1):
            angle = 2.0 * math.pi * index / steps
            px = round(x + radius * math.cos(angle))
            py = round(y + radius * math.sin(angle))

            if previous is not None:
                self.line(
                    previous[0],
                    previous[1],
                    px, py,
                    width, color,
                )

            previous = (px, py)

    def draw_crosshair(self, x, y, size,
                       width, color):
        # Crosshair stays inside the selected shape.
        extent = max(1, int(size * 0.20))

        if self.crosshair.get() == "Plus":
            self.line(
                x - extent, y,
                x + extent, y,
                width, color,
            )
            self.line(
                x, y - extent,
                x, y + extent,
                width, color,
            )
            return

        diag = max(1, int(extent * 0.70))
        self.line(
            x - diag, y - diag,
            x + diag, y + diag,
            width, color,
        )
        self.line(
            x - diag, y + diag,
            x + diag, y - diag,
            width, color,
        )

    def draw_shape(self, x, y, size,
                   width, color, style):
        if style == "Circle":
            self.draw_circle(
                x, y, size, width, color
            )
            return

        if style == "Square":
            half = size // 2
            points = [
                (x - half, y - half),
                (x + half, y - half),
                (x + half, y + half),
                (x - half, y + half),
            ]
        else:
            side_counts = {
                "Triangle": 3,
                "Pentagon": 5,
                "Hexagon": 6,
                "Octagon": 8,
            }
            points = self.polygon_points(
                x,
                y,
                size,
                side_counts[style],
            )

        self.draw_polygon(
            points,
            width,
            color,
        )

    def draw_overlay(self):
        if not self.enabled.get():
            return

        x, y = self.pointer()
        color = rgb_tuple(self.color)
        width = self.thickness.get()
        size = self.shape_size.get()
        style = self.style.get()

        # Draw the selected outside shape first.
        self.draw_shape(
            x, y,
            size,
            width,
            color,
            style,
        )

        # Draw only the selected crosshair inside.
        self.draw_crosshair(
            x, y,
            size,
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
            self.draw_overlay()
            self.present()
            self.root.after(10, self.tick)
        except tk.TclError:
            pass

    def choose_color(self):
        result = colorchooser.askcolor(
            color=self.color,
            title="Overlay line color",
        )

        if result[1]:
            self.color = result[1]
            self.swatch.configure(
                bg=self.color
            )

    def add_shape_button(self, parent, text):
        tk.Radiobutton(
            parent,
            text=text,
            variable=self.style,
            value=text,
        ).pack(
            side="left",
            padx=5,
            pady=3,
        )

    def build_controls(self):
        tk.Label(
            self.root,
            text="Mouse Shape + Crosshair Overlay",
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=(12, 4))

        tk.Label(
            self.root,
            text=(
                "Choose Plus only or X only.\n"
                "The crosshair stays inside the shape."
            ),
        ).pack(pady=(0, 6))

        tk.Checkbutton(
            self.root,
            text="Enable overlay",
            variable=self.enabled,
        ).pack(
            anchor="w",
            padx=14,
            pady=3,
        )

        shape_box = tk.LabelFrame(
            self.root,
            text="Outer shape",
        )
        shape_box.pack(
            fill="x",
            padx=14,
            pady=5,
        )

        row1 = tk.Frame(shape_box)
        row1.pack(anchor="w", padx=5)
        self.add_shape_button(row1, "Square")
        self.add_shape_button(row1, "Circle")
        self.add_shape_button(row1, "Triangle")

        row2 = tk.Frame(shape_box)
        row2.pack(anchor="w", padx=5)
        self.add_shape_button(row2, "Pentagon")
        self.add_shape_button(row2, "Hexagon")
        self.add_shape_button(row2, "Octagon")

        cross_box = tk.LabelFrame(
            self.root,
            text="Inside crosshair",
        )
        cross_box.pack(
            fill="x",
            padx=14,
            pady=5,
        )

        tk.Radiobutton(
            cross_box,
            text="Plus only  +",
            variable=self.crosshair,
            value="Plus",
        ).pack(
            side="left",
            padx=10,
            pady=5,
        )

        tk.Radiobutton(
            cross_box,
            text="X only  X",
            variable=self.crosshair,
            value="X",
        ).pack(
            side="left",
            padx=10,
            pady=5,
        )

        size_box = tk.LabelFrame(
            self.root,
            text="Shape size",
        )
        size_box.pack(
            fill="x",
            padx=14,
            pady=5,
        )

        for value in (100, 150, 200, 250):
            tk.Radiobutton(
                size_box,
                text=(
                    str(value)
                    + " x "
                    + str(value)
                ),
                variable=self.shape_size,
                value=value,
            ).pack(
                anchor="w",
                padx=8,
                pady=1,
            )

        thick_box = tk.LabelFrame(
            self.root,
            text="Line thickness",
        )
        thick_box.pack(
            fill="x",
            padx=14,
            pady=5,
        )

        for pixels in (1, 2):
            label = str(pixels) + " pixel"
            if pixels != 1:
                label += "s"

            tk.Radiobutton(
                thick_box,
                text=label,
                variable=self.thickness,
                value=pixels,
            ).pack(
                side="left",
                padx=10,
                pady=5,
            )

        color_row = tk.Frame(self.root)
        color_row.pack(
            fill="x",
            padx=14,
            pady=6,
        )

        tk.Button(
            color_row,
            text="Choose line color",
            command=self.choose_color,
        ).pack(side="left")

        self.swatch = tk.Label(
            color_row,
            text="     ",
            bg=self.color,
            relief="sunken",
        )
        self.swatch.pack(
            side="left",
            padx=12,
        )

        info = (
            "All-monitor area: "
            + str(self.vw)
            + " x "
            + str(self.vh)
            + "\nVirtual origin: "
            + str(self.vx)
            + ", "
            + str(self.vy)
        )

        tk.Label(
            self.root,
            text=info,
            justify="left",
        ).pack(
            anchor="w",
            padx=14,
            pady=5,
        )

        tk.Button(
            self.root,
            text="Exit",
            width=12,
            command=self.close,
        ).pack(pady=6)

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
