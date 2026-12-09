import os
import string
import json
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

IMG_EXT = {'.ico','.png','.bmp','.jpg','.jpeg','.gif','.webp'}

class DOSBrowser(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('WJ File Browser')
        self.geometry('1000x700')
        self.minsize(720, 480)
        self.bg = '#000080'
        self.fg = '#FFFFFF'
        self.path = os.path.abspath(os.sep)
        self.icon_size = 128
        self.zoom_percent = 100
        self.photo = None
        self.thumb_cache = {}
        self.right_items = []
        self.syncing_selection = False
        self.data_file = os.path.join(os.path.expanduser('~'), '.dos_browser_favorites.json')
        self.favorites = {}
        self.folder_notes = {}
        self.default_folder = os.path.expanduser('~')
        self.load_data()
        self.icon_files = []
        self.icon_index = 0
        self.make_ui()
        self.apply_colors()
        start=self.default_folder
        if not os.path.isdir(start):
            start=os.path.expanduser('~')
        self.open_path(start)


    def load_data(self):
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                d=json.load(f)
            self.favorites=d.get('favorites', {})
            self.folder_notes=d.get('folder_notes', {})
            self.default_folder=d.get(
                'default_folder', os.path.expanduser('~')
            )
        except Exception:
            self.favorites={}
            self.folder_notes={}
            self.default_folder=os.path.expanduser('~')

    def save_data(self):
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'favorites':self.favorites,
                    'folder_notes':self.folder_notes,
                    'default_folder':self.default_folder
                }, f, indent=2)
        except Exception as e:
            messagebox.showerror('Save favorites', str(e))

    def favorite_selected_file(self):
        p=self.selected_path()
        if not p or not os.path.isfile(p):
            messagebox.showinfo(
                'Favorite File',
                'Select a file or photo on the left first.'
            )
            return
        if p in self.favorites:
            del self.favorites[p]
            msg='Removed file from favorites'
        else:
            self.favorites[p]={
                'name':os.path.basename(p),
                'kind':'file'
            }
            msg='File added to favorites'
        self.save_data()
        self.status.config(text=msg + ': ' + p)

    def toggle_favorite(self):
        p=self.selected_path() or self.path
        if p in self.favorites:
            del self.favorites[p]
            msg='Removed from favorites'
        else:
            self.favorites[p]={'name':os.path.basename(p) or p}
            msg='Added to favorites'
        self.save_data()
        self.status.config(text=msg + ': ' + p)

    def show_favorites(self):
        win=tk.Toplevel(self)
        win.title('Favorite Files and Photos')
        win.geometry('720x430')
        lb=tk.Listbox(win)
        lb.pack(fill='both', expand=True, padx=8, pady=8)
        paths=[p for p in self.favorites if os.path.isfile(p)]
        for p in paths:
            lb.insert('end', os.path.basename(p) + '    ' + p)

        def chosen():
            sel=lb.curselection()
            if not sel:
                return None
            return paths[sel[0]]

        def bring_up(event=None):
            p=chosen()
            if not p:
                return
            if not os.path.exists(p):
                messagebox.showwarning(
                    'Favorite File',
                    'That favorite no longer exists.'
                )
                return
            folder=os.path.dirname(p)
            self.open_path(folder)
            for item in self.tree.get_children():
                tags=self.tree.item(item,'tags')
                if tags and tags[0] == p:
                    self.tree.selection_set(item)
                    self.tree.focus(item)
                    self.tree.see(item)
                    self.selection_changed()
                    break
            win.destroy()

        def open_file():
            p=chosen()
            if not p:
                return
            try:
                os.startfile(p)
            except Exception as e:
                messagebox.showerror('Open favorite',str(e))

        def remove_fav():
            p=chosen()
            if not p:
                return
            self.favorites.pop(p,None)
            self.save_data()
            win.destroy()
            self.show_favorites()

        lb.bind('<Double-1>', bring_up)
        buttons=tk.Frame(win)
        buttons.pack(fill='x', padx=8, pady=(0,8))
        tk.Button(buttons,text='Bring Up',
                  command=bring_up).pack(side='left')
        tk.Button(buttons,text='Open File',
                  command=open_file).pack(side='left',padx=5)
        tk.Button(buttons,text='Remove Favorite',
                  command=remove_fav).pack(side='left')

    def edit_folder_note(self):
        win=tk.Toplevel(self)
        win.title('Folder Note - ' + self.path)
        win.geometry('600x360')
        tk.Label(win,text=self.path,anchor='w').pack(fill='x',padx=8,pady=5)
        text=tk.Text(win,wrap='word')
        text.pack(fill='both',expand=True,padx=8,pady=5)
        text.insert('1.0',self.folder_notes.get(self.path,''))
        def save_note():
            note=text.get('1.0','end-1c')
            if note.strip(): self.folder_notes[self.path]=note
            else: self.folder_notes.pop(self.path,None)
            self.save_data()
            self.status.config(text='Folder note saved')
            win.destroy()
        tk.Button(win,text='Save Note',command=save_note).pack(pady=8)

    def make_ui(self):
        bar = tk.Frame(self)
        bar.pack(fill='x')
        tk.Button(bar, text='Up', command=self.go_up).pack(side='left')
        self.drive_var = tk.StringVar()
        self.drive_box = ttk.Combobox(bar, textvariable=self.drive_var, width=5, state='readonly')
        self.drive_box['values'] = self.drives()
        self.drive_box.pack(side='left', padx=4)
        self.drive_box.bind('<<ComboboxSelected>>', self.change_drive)
        tk.Button(bar, text='Background', command=self.pick_bg).pack(side='left')
        tk.Button(bar, text='Font Color', command=self.pick_fg).pack(side='left')
        tk.Button(bar, text='Refresh', command=self.refresh).pack(side='left')
        tk.Button(bar, text='Set Default Folder',
                  command=self.set_default_folder).pack(side='left')
        tk.Button(bar, text='Fav File',
                  command=self.favorite_selected_file).pack(side='left')
        tk.Button(bar, text='Bring Up Fav',
                  command=self.show_favorites).pack(side='left')
        tk.Button(bar, text='Folder Note',
                  command=self.edit_folder_note).pack(side='left')
        self.path_label = tk.Label(bar, anchor='w')
        self.path_label.pack(side='left', fill='x', expand=True, padx=8)

        main = tk.PanedWindow(self, orient='horizontal', sashwidth=5)
        main.pack(fill='both', expand=True)

        left = tk.Frame(main)
        right = tk.Frame(main)
        main.add(left, minsize=300)
        main.add(right, minsize=300)

        self.tree = ttk.Treeview(left, columns=('type','size'), show='headings')
        self.tree.heading('type', text='Name / Type')
        self.tree.heading('size', text='Size')
        self.tree.column('type', width=300, anchor='w')
        self.tree.column('size', width=100, anchor='e')
        sy = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sy.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sy.pack(side='right', fill='y')
        self.tree.bind('<Double-1>', self.activate)
        self.tree.bind('<Return>', self.activate)
        self.tree.bind('<<TreeviewSelect>>', self.selection_changed)
        self.tree.bind('<Up>', self.left_key_select)
        self.tree.bind('<Down>', self.left_key_select)

        sizebar = tk.Frame(right)
        sizebar.pack(fill='x')
        for s in (64,128,256,512):
            tk.Button(sizebar, text=f'{s}x{s}',
                      command=lambda n=s:self.set_size(n)).pack(side='left')
        tk.Button(sizebar, text='<', command=lambda:self.step_icon(-1)).pack(side='left', padx=(12,0))
        tk.Button(sizebar, text='>', command=lambda:self.step_icon(1)).pack(side='left')
        tk.Label(sizebar, text='  Photo Zoom:').pack(side='left')
        tk.Button(sizebar, text='-', command=lambda:self.zoom(-25)).pack(side='left')
        self.zoom_label = tk.Label(sizebar, text='100%', width=6)
        self.zoom_label.pack(side='left')
        tk.Button(sizebar, text='+', command=lambda:self.zoom(25)).pack(side='left')
        tk.Button(sizebar, text='Reset', command=self.zoom_reset).pack(side='left')

        canvas_frame = tk.Frame(right)
        canvas_frame.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(canvas_frame, highlightthickness=0)
        sx = ttk.Scrollbar(canvas_frame, orient='horizontal', command=self.canvas.xview)
        sy2 = ttk.Scrollbar(canvas_frame, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=sx.set, yscrollcommand=sy2.set)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        sy2.grid(row=0,column=1,sticky='ns')
        sx.grid(row=1,column=0,sticky='ew')
        canvas_frame.rowconfigure(0,weight=1)
        canvas_frame.columnconfigure(0,weight=1)
        self.canvas.bind('<Button-1>', self.right_click_select)
        self.canvas.bind('<Left>', lambda e:self.right_key_select(-1))
        self.canvas.bind('<Right>', lambda e:self.right_key_select(1))
        self.canvas.bind('<Up>', lambda e:self.right_key_select(-1))
        self.canvas.bind('<Down>', lambda e:self.right_key_select(1))
        self.canvas.bind('<MouseWheel>', self.photo_mouse_wheel)
        self.canvas.bind('<Button-4>',
                         lambda e:self.mouse_wheel_linux(-1))
        self.canvas.bind('<Button-5>',
                         lambda e:self.mouse_wheel_linux(1))
        self.info = tk.Label(right, anchor='center')
        self.info.pack(fill='x')

        self.status = tk.Label(self, anchor='w')
        self.status.pack(fill='x')

    def apply_colors(self):
        self.configure(bg=self.bg)
        for w in (self.path_label,self.info,self.status,self.canvas):
            w.configure(bg=self.bg)
            if not isinstance(w, tk.Canvas): w.configure(fg=self.fg)
        for w in self.winfo_children():
            if isinstance(w, tk.Frame):
                w.configure(bg=self.bg)
        self.show_preview()

    def pick_bg(self):
        c=colorchooser.askcolor(self.bg, title='Choose background color')[1]
        if c: self.bg=c; self.apply_colors()

    def pick_fg(self):
        c=colorchooser.askcolor(self.fg, title='Choose font color')[1]
        if c: self.fg=c; self.apply_colors()

    def drives(self):
        return [f'{c}:\\' for c in string.ascii_uppercase if os.path.exists(f'{c}:\\')]

    def open_path(self, path):
        try:
            path=os.path.abspath(path)
            names=sorted(os.listdir(path), key=lambda n:(not os.path.isdir(os.path.join(path,n)), n.lower()))
        except Exception as e:
            messagebox.showerror('Open folder', str(e)); return
        self.path=path
        self.path_label.config(text=path)
        self.tree.delete(*self.tree.get_children())
        self.tree.insert('', 'end', iid='..', values=('[DIR] ..',''))
        self.icon_files=[]
        self.preview_files=[]
        for name in names:
            full=os.path.join(path,name)
            try:
                if os.path.isdir(full):
                    self.tree.insert('', 'end', values=(f'[DIR] {name}',''), tags=(full,))
                else:
                    size=os.path.getsize(full)
                    self.tree.insert('', 'end', values=(name,self.format_size(size)), tags=(full,))
                    if os.path.splitext(name)[1].lower() in IMG_EXT:
                        self.icon_files.append(full)
                        self.preview_files.append(full)
                    else:
                        self.preview_files.append(full)
            except OSError: pass
        drive=os.path.splitdrive(path)[0] + '\\'
        if drive in self.drives(): self.drive_var.set(drive)
        note='  |  NOTE' if path in self.folder_notes else ''
        fav='  |  FAVORITE' if path in self.favorites else ''
        self.status.config(text=f'{len(names)} items   |   Files: {len(self.preview_files)}   |   Images: {len(self.icon_files)}{fav}{note}')
        self.show_folder_view()

    def set_default_folder(self):
        if not os.path.isdir(self.path):
            return
        self.default_folder=self.path
        self.save_data()
        self.status.config(
            text='Default folder set: ' + self.default_folder
        )

    def change_drive(self, event=None):
        d=self.drive_var.get()
        if d: self.open_path(d)

    def get_thumbnail(self, path, display_size):
        try:
            stamp=os.path.getmtime(path)
        except OSError:
            stamp=0
        key=(path,display_size,stamp)
        cached=self.thumb_cache.get(key)
        if cached is not None:
            return cached
        if Image is None:
            return None
        try:
            with Image.open(path) as source:
                image=source.convert('RGBA')
                image.thumbnail(
                    (display_size,display_size),
                    Image.Resampling.LANCZOS
                )
            photo=ImageTk.PhotoImage(image)
            self.thumb_cache[key]=photo
            if len(self.thumb_cache) > 400:
                self.thumb_cache.clear()
                self.thumb_cache[key]=photo
            return photo
        except Exception:
            return None

    def show_folder_view(self):
        self.canvas.delete('all')
        self.right_items=[]
        x=20
        y=20
        gap=24
        display_size=max(
            16,
            int(self.icon_size*self.zoom_percent/100)
        )
        cell=max(self.icon_size,display_size)
        selected=self.selected_path()
        if selected in self.preview_files:
            self.icon_index=self.preview_files.index(selected)

        for index,path in enumerate(self.preview_files):
            ext=os.path.splitext(path)[1].lower()
            left=x-6
            top=y-6
            right=x+cell+6
            bottom=y+cell+34
            tag='file_%d' % index

            if path == selected:
                self.canvas.create_rectangle(
                    left,top,right,bottom,
                    outline='#FFFF00',
                    width=3,
                    tags=(tag,'select_box')
                )

            photo=None
            if ext in IMG_EXT:
                photo=self.get_thumbnail(path,display_size)
            if photo is not None:
                self.canvas.create_image(
                    x,y,
                    image=photo,
                    anchor='nw',
                    tags=(tag,)
                )
            else:
                self.canvas.create_rectangle(
                    x,y,x+cell,y+cell,
                    outline=self.fg,
                    tags=(tag,)
                )
                self.canvas.create_text(
                    x+cell//2,
                    y+cell//2,
                    text=ext[1:].upper() or 'FILE',
                    fill=self.fg,
                    tags=(tag,)
                )

            self.canvas.create_text(
                x+cell//2,
                y+cell+8,
                text=os.path.basename(path)[:24],
                fill=self.fg,
                anchor='n',
                tags=(tag,)
            )
            self.right_items.append((left,right,path))
            x += cell+gap

        height=cell+100
        self.canvas.configure(
            scrollregion=(0,0,max(x,600),max(height,400))
        )
        self.info.config(
            text=f'Folder view: {len(self.preview_files)} files '
                 f'at {self.icon_size}x{self.icon_size}'
        )

    def format_size(self,n):
        if n < 1024: return f'{n} B'
        if n < 1048576: return f'{n/1024:.1f} KB'
        return f'{n/1048576:.1f} MB'

    def selected_path(self):
        sel=self.tree.selection()
        if not sel: return None
        if sel[0]=='..': return os.path.dirname(self.path)
        tags=self.tree.item(sel[0],'tags')
        return tags[0] if tags else None

    def activate(self,event=None):
        p=self.selected_path()
        if not p:return
        if os.path.isdir(p): self.open_path(p)
        else:
            try: os.startfile(p)
            except Exception as e: messagebox.showerror('Open file',str(e))

    def left_key_select(self, event=None):
        self.after_idle(self.selection_changed)

    def right_key_select(self, direction):
        if not self.preview_files:
            return 'break'
        p=self.selected_path()
        if p in self.preview_files:
            self.icon_index=self.preview_files.index(p)
        self.icon_index=max(
            0,
            min(len(self.preview_files)-1,
                self.icon_index+direction)
        )
        p=self.preview_files[self.icon_index]
        self.select_file_in_left(p)
        self.scroll_right_to_selected()
        return 'break'

    def right_click_select(self, event):
        if not self.preview_files:
            return
        x=int(self.canvas.canvasx(event.x))
        for index,(left,right,path) in enumerate(self.right_items):
            if left <= x <= right:
                self.icon_index=index
                self.select_file_in_left(path)
                self.scroll_right_to_selected()
                self.canvas.focus_set()
                return

    def photo_mouse_wheel(self, event):
        if event.delta == 0:
            return 'break'
        direction=-1 if event.delta > 0 else 1
        return self.right_key_select(direction)

    def mouse_wheel_linux(self, direction):
        return self.right_key_select(direction)

    def select_file_in_left(self, path):
        if self.syncing_selection:
            return
        self.syncing_selection=True
        try:
            for item in self.tree.get_children():
                tags=self.tree.item(item,'tags')
                if tags and tags[0] == path:
                    if self.tree.selection() != (item,):
                        self.tree.selection_set(item)
                    self.tree.focus(item)
                    self.tree.see(item)
                    break
        finally:
            self.syncing_selection=False
        self.selection_changed()

    def selection_changed(self,event=None):
        if self.syncing_selection and event is not None:
            return
        p=self.selected_path()
        if not p:
            return
        if os.path.isfile(p):
            try:
                self.icon_index=self.preview_files.index(p)
            except ValueError:
                return
            self.show_folder_view()
            self.scroll_right_to_selected()
            self.info.config(text='Selected: ' + os.path.basename(p))
        else:
            self.info.config(text=os.path.basename(p))

    def scroll_right_to_selected(self):
        if not self.preview_files:
            return
        step=max(
            self.icon_size,
            int(self.icon_size*self.zoom_percent/100)
        )+24
        total=max(len(self.preview_files)*step+40,600)
        center=self.icon_index*step+20+(step/2)
        visible=max(self.canvas.winfo_width(),1)
        target=(center-visible/2)/total
        self.canvas.xview_moveto(max(0.0,min(1.0,target)))

    def zoom(self, delta):
        self.zoom_percent=max(25,min(400,self.zoom_percent+delta))
        self.zoom_label.config(text=f'{self.zoom_percent}%')
        self.show_folder_view()

    def zoom_reset(self):
        self.zoom_percent=100
        self.zoom_label.config(text='100%')
        self.show_folder_view()

    def set_size(self,n):
        self.icon_size=n
        self.show_folder_view()

    def step_icon(self,d):
        if not self.preview_files:
            return
        p=self.selected_path()
        if p in self.preview_files:
            self.icon_index=self.preview_files.index(p)
        self.icon_index=max(
            0,
            min(len(self.preview_files)-1,
                self.icon_index+d)
        )
        p=self.preview_files[self.icon_index]
        self.select_file_in_left(p)
        self.scroll_right_to_selected()

    def show_preview(self):
        self.canvas.delete('all')
        if not self.icon_files:
            self.info.config(text='Select an image or icon file')
            return
        p=self.icon_files[self.icon_index%len(self.icon_files)]
        if Image is None:
            self.info.config(text='Install Pillow for image/icon preview: py -m pip install pillow')
            return
        try:
            im=Image.open(p).convert('RGBA')
            im.thumbnail((self.icon_size,self.icon_size), Image.Resampling.LANCZOS)
            self.photo=ImageTk.PhotoImage(im)
            pad=40
            self.canvas.configure(scrollregion=(0,0,max(self.icon_size+pad*2,600),max(self.icon_size+pad*2,500)))
            self.canvas.create_image(pad,pad,image=self.photo,anchor='nw')
            self.info.config(text=f'{os.path.basename(p)}   |   view: {self.icon_size}x{self.icon_size}')
        except Exception as e:self.info.config(text=f'Cannot preview: {e}')

    def go_up(self): self.open_path(os.path.dirname(self.path))
    def refresh(self): self.open_path(self.path)

if __name__=='__main__':
    DOSBrowser().mainloop()
