# -*- coding: utf-8 -*-
"""乐铺PC · 带界面的电脑端（原生窗口，不是网页）。

左边商品列表，右边改这件商品（名称/价格/介绍/闲鱼链接/摆放），
上架新商品走弹窗；顶部改店名，底部显示公网地址。
HTTP 8765 / 发现 8766 / 语音 8767 / 公网隧道 / 公网公告 都在后台线程里跑。
"""
import os
import sys
import shutil
import threading
import traceback
import webbrowser

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LOG_DIR = os.path.join(BASE, "店")
os.makedirs(LOG_DIR, exist_ok=True)
LOG = os.path.join(LOG_DIR, "乐铺PC.log")
try:
    _log = open(LOG, "a", encoding="utf-8", buffering=1)
    sys.stdout = _log
    sys.stderr = _log
except Exception:
    pass


def log(*a):
    try:
        print(*a, flush=True)
    except Exception:
        pass


def excepthook(t, v, tb):
    log("".join(traceback.format_exception(t, v, tb)))
    try:
        import tkinter.messagebox as mb
        mb.showerror("乐铺PC 出错", "%s: %s" % (t.__name__, v))
    except Exception:
        pass


sys.excepthook = excepthook

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import 店主模式 as be

from PIL import Image, ImageTk

BG = "#0f1621"
CARD = "#16202e"
FG = "#dce6f2"
SUB = "#8ea3bd"
OK = "#8cf0ce"
BLUE = "#2f6df6"
FONT = ("Microsoft YaHei", 10)
FONT_B = ("Microsoft YaHei", 10, "bold")
FONT_T = ("Microsoft YaHei", 15, "bold")


class App:
    def __init__(self, root):
        self.root = root
        self.items = []
        self.cur = -1
        self.photo = None

        root.title("乐铺PC · 电脑当服务器")
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(1180, int(sw * 0.80)), min(760, int(sh * 0.78))
        root.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 4)))
        root.minsize(960, 600)
        root.configure(bg=BG)
        try:
            root.iconbitmap(os.path.join(BASE, "logo.ico"))
        except Exception:
            pass

        self._style()
        self._top()
        self._body()
        self._bottom()

        self.reload()
        if self.items:
            self.cur = 0
            self.tree.selection_set("0")
            self.on_select()
        self.tick()

    # ── 外观 ──────────────────────────────────────────
    def _style(self):
        s = ttk.Style()
        try:
            s.theme_use("clam")
        except Exception:
            pass
        s.configure(".", background=BG, foreground=FG, font=FONT)
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=CARD)
        s.configure("TLabel", background=BG, foreground=FG, font=FONT)
        s.configure("Sub.TLabel", background=BG, foreground=SUB, font=FONT)
        s.configure("Card.TLabel", background=CARD, foreground=FG, font=FONT)
        s.configure("CardSub.TLabel", background=CARD, foreground=SUB, font=FONT)
        s.configure("Title.TLabel", background=BG, foreground=FG, font=FONT_T)
        s.configure("Ok.TLabel", background=BG, foreground=OK, font=FONT)
        s.configure("TButton", font=FONT, padding=(10, 5))
        s.configure("Ghost.TButton", font=FONT_B, padding=(12, 6), background="#22314a", foreground="#dce6f2")
        s.map("Ghost.TButton", background=[("active", "#2d4058")], foreground=[("active", "#ffffff")])
        s.configure("Accent.TButton", font=FONT_B, padding=(12, 6),
                    background=BLUE, foreground="#fff")
        s.map("Accent.TButton", background=[("active", "#3f7cff")])
        s.configure("TEntry", fieldbackground="#0b111a", foreground=FG, insertcolor=FG)
        s.configure("Treeview", background="#0b111a", fieldbackground="#0b111a",
                    foreground=FG, rowheight=28, font=FONT, borderwidth=0)
        s.configure("Treeview.Heading", background="#1b2636", foreground=SUB, font=FONT_B)
        s.map("Treeview", background=[("selected", "#1f3a63")], foreground=[("selected", "#fff")])

    def _top(self):
        bar = ttk.Frame(self.root)
        bar.pack(fill="x", padx=16, pady=(12, 6))

        try:
            im = Image.open(os.path.join(BASE, "logo.png")).convert("RGBA").resize((44, 44), Image.LANCZOS)
            self.photo = ImageTk.PhotoImage(im)
            ttk.Label(bar, image=self.photo).pack(side="left", padx=(0, 12))
        except Exception:
            pass

        ttk.Label(bar, text="乐铺PC", style="Title.TLabel").pack(side="left")
        ttk.Label(bar, text="电脑当服务器", style="Sub.TLabel").pack(side="left", padx=(10, 22))

        ttk.Button(bar, text="复制公网地址", command=self.copy_url).pack(side="right")
        ttk.Label(bar, text="店名", style="Sub.TLabel").pack(side="left")
        self.name_var = tk.StringVar(value=be.shop_name())
        e = ttk.Entry(bar, textvariable=self.name_var, width=16)
        e.pack(side="left", padx=(6, 8))
        e.bind("<Return>", lambda _e: self.save_name())
        ttk.Button(bar, text="保存店名", command=self.save_name).pack(side="left")

    def _body(self):
        body = ttk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=16, pady=6)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0, minsize=410)
        body.rowconfigure(0, weight=1)

        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew")

        head = ttk.Frame(left)
        head.pack(fill="x")
        ttk.Label(head, text="商品列表", style="Sub.TLabel").pack(side="left")
        self.st_count = ttk.Label(head, text="", style="Ok.TLabel")
        self.st_count.pack(side="left", padx=10)
        ttk.Button(head, text="刷新", command=self.reload).pack(side="right")

        wrap = ttk.Frame(left)
        wrap.pack(fill="both", expand=True, pady=(6, 0))
        cols = ("idx", "title", "price", "link", "model")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        for c, t, w in (("idx", "#", 42), ("title", "商品名", 140), ("price", "价格", 80),
                        ("link", "闲鱼链接", 210), ("model", "模型文件", 130)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w", stretch=(c == "link"))
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        right = ttk.Frame(body, style="Card.TFrame")
        right.grid(row=0, column=1, sticky="ns", padx=(14, 0), ipadx=12, ipady=4)

        ttk.Label(right, text="编辑选中的商品", style="Card.TLabel", font=FONT_B).pack(anchor="w", pady=(6, 2))

        self.v_title = tk.StringVar()
        self.v_price = tk.StringVar()
        self.v_link = tk.StringVar()
        self.v_desc = tk.StringVar()
        self.v_px, self.v_py, self.v_pz = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_sk, self.v_ry = tk.StringVar(), tk.StringVar()

        def row(label, var, hint=""):
            f = ttk.Frame(right, style="Card.TFrame")
            f.pack(fill="x", pady=3)
            ttk.Label(f, text=label, style="CardSub.TLabel", width=8).pack(side="left")
            ttk.Entry(f, textvariable=var, width=14).pack(side="left", fill="x", expand=True)
            if hint:
                ttk.Label(f, text=hint, style="CardSub.TLabel").pack(side="left", padx=(6, 0))

        row("商品名", self.v_title)
        row("价格", self.v_price)
        row("闲鱼链接", self.v_link)
        row("介绍", self.v_desc)

        ttk.Label(right, text="摆放（左右/上下/前后 米 · 大小倍数 · 朝向度）",
                  style="CardSub.TLabel").pack(anchor="w", pady=(10, 2))
        grid = ttk.Frame(right, style="Card.TFrame")
        grid.pack(fill="x")
        for lbl, var in (("左右", self.v_px), ("上下", self.v_py), ("前后", self.v_pz),
                         ("大小", self.v_sk), ("朝向", self.v_ry)):
            f = ttk.Frame(grid, style="Card.TFrame")
            f.pack(side="left", padx=(0, 5))
            ttk.Label(f, text=lbl, style="CardSub.TLabel").pack()
            ttk.Entry(f, textvariable=var, width=6).pack()

        f2 = ttk.Frame(right, style="Card.TFrame")
        f2.pack(fill="x", pady=(12, 6))
        ttk.Button(f2, text="保存这件", style="Accent.TButton", command=self.save_item).pack(side="left")
        ttk.Button(f2, text="删除", command=self.del_item).pack(side="left", padx=6)
        ttk.Button(f2, text="预览这件", command=self.preview).pack(side="left")

        ttk.Label(right, text="　", style="CardSub.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Button(right, text="＋ 上架新商品", style="Ghost.TButton", command=self.open_add).pack(anchor="w", fill="x")

    def _bottom(self):
        info = ttk.Frame(self.root)
        info.pack(fill="x", padx=16, pady=(2, 0))
        self.st_net = ttk.Label(info, text="公网：申请中…", style="Sub.TLabel")
        self.st_net.pack(side="left")

        bar = ttk.Frame(self.root)
        bar.pack(fill="x", padx=16, pady=(2, 10))
        self.st_tip = ttk.Label(bar, text="", style="Sub.TLabel")
        self.st_tip.pack(side="left")
        ttk.Button(bar, text="打开 3D 预览窗口", command=self.preview).pack(side="right")
        ttk.Button(bar, text="打开后台网页", command=lambda: webbrowser.open(
            "http://127.0.0.1:%d/admin" % be.HTTP_PORT)).pack(side="right", padx=8)

    # ── 数据 ─────────────────────────────────────────
    def reload(self):
        self.items = be.read_catalog()
        self.tree.delete(*self.tree.get_children())
        for i, it in enumerate(self.items):
            self.tree.insert("", "end", iid=str(i), values=(
                i + 1, it.get("title", ""), it.get("price", ""),
                (it.get("link") or "（用全店链接）"), os.path.basename(it.get("path", "")),
            ))
        self.st_count.configure(text="共 %d 件" % len(self.items))
        if 0 <= self.cur < len(self.items):
            self.tree.selection_set(str(self.cur))

    def on_select(self, _e=None):
        sel = self.tree.selection()
        if not sel:
            return
        self.cur = int(sel[0])
        it = self.items[self.cur]
        for var, key in ((self.v_title, "title"), (self.v_price, "price"),
                         (self.v_link, "link"), (self.v_desc, "desc")):
            var.set(str(it.get(key, "") or ""))
        for var, key in ((self.v_px, "posX"), (self.v_py, "posY"), (self.v_pz, "posZ"),
                         (self.v_sk, "scaleK"), (self.v_ry, "rotY")):
            v = it.get(key)
            var.set("" if v is None else str(v))

    @staticmethod
    def _num(s):
        s = (s or "").strip()
        if not s:
            return None
        try:
            return float(s)
        except Exception:
            return None

    def save_item(self):
        if not (0 <= self.cur < len(self.items)):
            messagebox.showinfo("乐铺PC", "先在左边选一件商品")
            return
        it = self.items[self.cur]
        it["title"] = self.v_title.get().strip() or it.get("title", "未命名")
        it["price"] = self.v_price.get().strip()
        it["link"] = self.v_link.get().strip()
        it["desc"] = self.v_desc.get().strip()
        for key, var in (("posX", self.v_px), ("posY", self.v_py), ("posZ", self.v_pz),
                         ("scaleK", self.v_sk), ("rotY", self.v_ry)):
            v = self._num(var.get())
            if v is None:
                it.pop(key, None)
            else:
                it[key] = v
        be.write_catalog(self.items)
        log("  ✎ 保存商品「%s」" % it["title"])
        self.reload()
        self.st_tip.configure(text="已保存：%s（下次打开还是这样）" % it["title"])

    def del_item(self):
        if not (0 <= self.cur < len(self.items)):
            return
        it = self.items[self.cur]
        if not messagebox.askyesno("乐铺PC", "删掉「%s」？模型文件留在 models 里不删。" % it.get("title", "")):
            return
        self.items.pop(self.cur)
        be.write_catalog(self.items)
        self.cur = -1
        self.reload()
        self.st_tip.configure(text="已删除")

    def save_name(self):
        n = self.name_var.get().strip() or "乐铺XR"
        with open(be.NAME_FILE, "w", encoding="utf-8") as f:
            f.write(n)
        log("  ✎ 店名改成「%s」" % n)
        self.st_tip.configure(text="店名已保存：%s" % n)

    # ── 上架弹窗 ───────────────────────────────────────
    def open_add(self):
        win = tk.Toplevel(self.root)
        win.title("上架新商品")
        win.configure(bg=BG)
        win.geometry("480x400")
        try:
            win.iconbitmap(os.path.join(BASE, "logo.ico"))
        except Exception:
            pass
        ttk.Label(win, text="上架新商品", style="Title.TLabel").pack(anchor="w", padx=18, pady=(16, 8))

        v_t, v_p, v_l, v_d, v_f = (tk.StringVar() for _ in range(5))

        def row(label, var):
            f = ttk.Frame(win)
            f.pack(fill="x", padx=18, pady=4)
            ttk.Label(f, text=label, style="Sub.TLabel", width=8).pack(side="left")
            ttk.Entry(f, textvariable=var, width=24).pack(side="left", fill="x", expand=True)

        row("商品名", v_t)
        row("价格", v_p)
        row("闲鱼链接", v_l)
        row("介绍", v_d)

        ff = ttk.Frame(win)
        ff.pack(fill="x", padx=18, pady=4)
        ttk.Label(ff, text="模型", style="Sub.TLabel", width=8).pack(side="left")
        ttk.Entry(ff, textvariable=v_f, width=20).pack(side="left", fill="x", expand=True)

        def pick():
            f = filedialog.askopenfilename(
                title="选一个模型文件", parent=win,
                filetypes=[("3D 模型", "*.vrm *.glb *.gltf *.obj *.fbx *.ply *.spz *.spz4 *.sog"),
                           ("所有文件", "*.*")])
            if f:
                v_f.set(f)

        ttk.Button(ff, text="选文件", command=pick).pack(side="left", padx=(6, 0))

        def ok():
            title = v_t.get().strip()
            src = v_f.get().strip()
            if not title:
                messagebox.showinfo("乐铺PC", "先写商品名", parent=win)
                return
            if not src or not os.path.isfile(src):
                messagebox.showinfo("乐铺PC", "先选一个模型文件", parent=win)
                return
            os.makedirs(be.MODELS, exist_ok=True)
            name = os.path.basename(src)
            dst = os.path.join(be.MODELS, name)
            if os.path.normcase(src) != os.path.normcase(dst):
                shutil.copy2(src, dst)
            items = be.read_catalog()
            items.append({
                "title": title,
                "price": v_p.get().strip() or "面议",
                "desc": v_d.get().strip(),
                "link": v_l.get().strip(),
                "path": be.DEV_SHOP + name,
                "idx": len(items),
            })
            be.write_catalog(items)
            log("  ＋ 上架「%s」 %s" % (title, name))
            self.cur = len(items) - 1
            self.reload()
            self.st_tip.configure(text="已上架：%s（%s）" % (title, name))
            win.destroy()

        b = ttk.Frame(win)
        b.pack(fill="x", padx=18, pady=16)
        ttk.Button(b, text="上架", style="Accent.TButton", command=ok).pack(side="left")
        ttk.Button(b, text="取消", command=win.destroy).pack(side="left", padx=8)

    # ── 状态 / 预览 ───────────────────────────────────
    def copy_url(self):
        u = be.PUBLIC_URL.get("v") or ""
        if not u:
            messagebox.showinfo("乐铺PC", "公网地址还在申请，等十几秒再点")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(u)
        self.st_tip.configure(text="公网地址已复制：%s" % u)

    def preview(self):
        webbrowser.open("http://127.0.0.1:%d/preview%s" % (
            be.HTTP_PORT, ("?i=%d" % self.cur) if self.cur >= 0 else ""))

    def tick(self):
        u = be.PUBLIC_URL.get("v") or ""
        ips = be.local_ips()
        self.st_net.configure(text=("公网：" + u) if u else "公网：申请中…",
                              style=("Ok.TLabel" if u else "Sub.TLabel"))
        self.st_tip.configure(text="商品 %d 件 · 本机 %s · 端口 %d · 头显里点「进别人的店」就能进" % (
            len(self.items), ips[0] if ips else "-", be.HTTP_PORT))
        self.root.after(2000, self.tick)


def start_backend():
    import socket
    s = socket.socket()
    try:
        s.bind(("0.0.0.0", be.HTTP_PORT))
    except OSError:
        s.close()
        raise SystemExit("端口 %d 被占用：可能已经有一个乐铺PC在开着。" % be.HTTP_PORT)
    s.close()
    os.makedirs(be.MODELS, exist_ok=True)
    log("=" * 46)
    log(" 乐铺PC · 电脑当服务器  店名=%s" % be.shop_name())
    log("=" * 46)
    for fn in (be.serve_discovery, be.serve_voice, be.serve_http, be.start_tunnel, be.announce_loop):
        threading.Thread(target=fn, daemon=True).start()


def main():
    start_backend()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
