from tkinter import colorchooser, ttk
import base64, colorsys, ctypes, io, json, os, re, threading, time, tkinter as tk, urllib.request, webbrowser
from PIL import ImageGrab
import keyboard

try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass

CFG = os.path.join(os.environ.get("APPDATA", "."), "my_assistant.json")
DEF = {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.5-flash-lite",
       "key": "", "hotkey": "windows+shift+f23", "log": [], "asked": [],
       "bg": "#1f1f23", "field": "#2e2f33", "fg": "#ffffff", "accent": "#4285f4", "orb": "auto", "pos": "bottom",
       "wpct": 52, "hpct": 26, "dx": 0, "dy": 0, "alpha": 100, "fsize": 11, "orb_on": True, "anim": True, "solid": False, "autohide": False}
PRESETS = {"Тёмная": ("#1f1f23", "#2e2f33", "#ffffff", "#4285f4"), "Светлая": ("#ffffff", "#f1f3f4", "#202124", "#1a73e8"),
           "Неон": ("#0d0221", "#241734", "#f5f5ff", "#ff2a6d"), "Лес": ("#13231a", "#1f3a29", "#e8f5e9", "#43a047")}
COLORS = (("bg", "Фон"), ("field", "Поля и кнопки"), ("fg", "Текст"), ("accent", "Акцент"), ("orb", "Шарик"))
KEYS = {86: "<<Paste>>", 67: "<<Copy>>", 88: "<<Cut>>"}

def paste_fix(e):
    e.bind("<Control-KeyPress>", lambda ev: (e.event_generate(KEYS[ev.keycode]), "break")[1] if ev.keycode in KEYS else None)
    m = tk.Menu(e, tearoff=0); m.add_command(label="Вставить", command=lambda: e.event_generate("<<Paste>>"))
    e.bind("<Button-3>", lambda ev: m.tk_popup(ev.x_root, ev.y_root))

def load():
    try: return {**DEF, **json.load(open(CFG, encoding="utf-8"))}
    except Exception: return dict(DEF)

class App:
    def __init__(self):
        self.c = load(); self.bgw = []; self.btns = []; self.shot = None; self.visible = False; self.taps = 0; self.phase = 0.0
        r = self.root = tk.Tk(); r.withdraw(); r.overrideredirect(True); r.attributes("-topmost", True)
        self.bar = tk.Canvas(r, height=5, highlightthickness=0); self.bgw.append(self.bar); self.bar.pack(fill="x", padx=12, pady=(8, 4))
        self.segs = [self.bar.create_rectangle(0, 0, 0, 5, width=0) for _ in range(48)]
        top = tk.Frame(r); self.bgw.append(top); top.pack(fill="x", padx=12)
        self.orb = tk.Canvas(top, width=44, height=44, highlightthickness=0); self.bgw.append(self.orb); self.orb.pack(side="left")
        self.body = self.orb.create_oval(4, 4, 40, 40, width=0)
        for x in (16, 28): self.orb.create_oval(x - 2, 17, x + 2, 25, fill="white", width=0)
        self.orb.bind("<Button-1>", self.tap); self.orb.bind("<MouseWheel>", self.wheel)
        self.status = tk.Label(top, text="", fg="#9aa0a6", anchor="w"); self.bgw.append(self.status); self.status.pack(side="left", padx=8, fill="x", expand=True)
        for t, f in (("Закрыть", self.hide), ("Настройки", self.settings), ("Новый", self.new_chat), ("История", self.history)):
            b = tk.Button(top, text=t, command=f, relief="flat", padx=8); self.btns.append(b); b.pack(side="right", padx=3)
        self.chat = tk.Text(r, relief="flat", wrap="word", state="disabled", height=6, cursor="arrow")
        self.chat.pack(fill="both", expand=True, padx=12, pady=6)
        self.chat.tag_config("me", spacing1=6); self.chat.tag_config("bot", spacing1=6)
        self.chat.tag_config("link", foreground="#8ab4f8", underline=True)
        row = tk.Frame(r); self.bgw.append(row); row.pack(fill="x", padx=12, pady=(0, 10))
        self.entry = tk.Entry(row, relief="flat"); paste_fix(self.entry)
        self.entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 6))
        b = tk.Button(row, text="Голос", command=self.voice, relief="flat", padx=10); self.btns.append(b); b.pack(side="left", padx=3)
        self.sendb = tk.Button(row, text="Отправить", command=self.send, relief="flat", padx=10); self.sendb.pack(side="left")
        self.entry.bind("<Return>", lambda e: self.send()); r.bind("<Escape>", lambda e: self.hide())
        for m in self.c["log"]: self.add(m["content"], "me" if m["role"] == "user" else "bot")
        self.theme(); r.bind("<FocusOut>", lambda e: r.after(250, self.lost)); self.animate(); self.bind_key()
        if not self.c["key"]: r.after(500, lambda: (self.invoke(), self.settings()))

    def lost(self):
        if self.visible and self.c["autohide"] and self.root.focus_displayof() is None: self.hide()

    def theme(self):
        c = self.c; self.root.configure(bg=c["bg"]); self.root.attributes("-alpha", c["alpha"] / 100)
        for w in self.bgw: w.configure(bg=c["bg"])
        self.chat.configure(bg=c["bg"], fg=c["fg"], font=("Segoe UI", int(c["fsize"])))
        self.chat.tag_config("me", foreground=c["accent"])
        for b in self.btns: b.configure(bg=c["field"], fg=c["fg"], activebackground=c["accent"])
        self.sendb.configure(bg=c["accent"], fg="#ffffff")
        self.entry.configure(bg=c["field"], fg=c["fg"], insertbackground=c["fg"], font=("Segoe UI", int(c["fsize"]) + 1))
        if c["orb_on"]: self.orb.pack(side="left", before=self.status)
        else: self.orb.pack_forget()
        if c["orb"] != "auto": self.orb.itemconfig(self.body, fill=c["orb"])
        if c["solid"]:
            for s_ in self.segs: self.bar.itemconfig(s_, fill=c["accent"])

    def place(self):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight(); c = self.c
        w, h = int(sw * c["wpct"] / 100), max(int(sh * c["hpct"] / 100), 260)
        x = {"left": 20, "right": sw - w - 20}.get(c["pos"], (sw - w) // 2)
        y = {"top": 20, "bottom": sh - h - 48, "center": (sh - h) // 2}.get(c["pos"], (sh - h) // 2)
        self.root.geometry(f"{w}x{h}+{max(0, x + int(c['dx']))}+{max(0, y + int(c['dy']))}")

    def bind_key(self):
        for h in getattr(self, "hks", []):
            try: keyboard.remove_hotkey(h)
            except Exception: pass
        self.hks = []
        for hk in (self.c["hotkey"], "ctrl+alt+space"):
            try: self.hks.append(keyboard.add_hotkey(hk, lambda: self.root.after(0, self.invoke), suppress=hk != "ctrl+alt+space"))
            except Exception: pass

    def animate(self):
        if self.visible and self.c["anim"]:
            self.phase = (self.phase + 0.02) % 1; w = max(self.bar.winfo_width(), 48); n = len(self.segs)
            for i, s in enumerate(self.segs):
                if self.c["solid"]: self.bar.coords(s, w * i / n, 0, w * (i + 1) / n + 1, 5); continue
                col = "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hsv_to_rgb((self.phase + i / n * 0.6) % 1, 0.75, 1))
                self.bar.coords(s, w * i / n, 0, w * (i + 1) / n + 1, 5); self.bar.itemconfig(s, fill=col)
            if self.c["orb"] == "auto": self.orb.itemconfig(self.body, fill="#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hsv_to_rgb(self.phase, 0.7, 1)))
        self.root.after(60, self.animate)

    def invoke(self):
        if self.visible: return self.hide()
        self.root.withdraw(); self.root.update(); time.sleep(0.15)
        try:
            img = ImageGrab.grab(); img.thumbnail((1280, 1280)); b = io.BytesIO(); img.convert("RGB").save(b, "JPEG", quality=70)
            self.shot = base64.b64encode(b.getvalue()).decode()
        except Exception: self.shot = None
        self.place(); self.theme(); self.root.deiconify(); self.root.lift()
        self.root.focus_force(); self.entry.focus_set(); self.visible = True
        self.status.config(text="Экран виден ассистенту" if self.shot else "Экран не получен")

    def hide(self): self.visible = False; self.root.withdraw()

    def add(self, text, tag):
        self.chat.config(state="normal"); start = self.chat.index("end-1c")
        self.chat.insert("end", text + "\n", tag)
        for m in re.finditer(r"https?://[^\s)]+", text):
            a, b = f"{start}+{m.start()}c", f"{start}+{m.end()}c"; name = f"l{m.start()}{start}"
            self.chat.tag_add("link", a, b); self.chat.tag_add(name, a, b)
            self.chat.tag_bind(name, "<Button-1>", lambda e, u=m.group(): webbrowser.open(u))
        self.chat.config(state="disabled"); self.chat.see("end")

    def save(self): json.dump(self.c, open(CFG, "w", encoding="utf-8"), ensure_ascii=False)
    def remember(self, key, role, text):
        self.c[key] = (self.c[key] + [{"role": role, "content": text}])[-40:]; self.save()

    def send(self):
        q = self.entry.get().strip()
        if not q: return
        self.entry.delete(0, "end"); past = self.c["log"][-10:]; shot = self.shot
        self.add(q, "me"); self.remember("log", "user", q); self.remember("asked", "user", q); self.status.config(text="Думаю…")
        threading.Thread(target=self.ask, args=(q, past, shot), daemon=True).start()

    def ask(self, q, past, shot):
        content = [{"type": "text", "text": q}]
        if shot: content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + shot}})
        msgs = [{"role": "system", "content": "Отвечай кратко, на языке вопроса. Картинка, если есть, это экран компьютера. Ссылки давай полные, без Markdown, только в которых уверен."}] + past + [{"role": "user", "content": content if shot else q}]
        base = self.c["url"].rstrip("/"); models = [self.c["model"]] + (["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"] if "googleapis" in base else [])
        out = "Нет связи с сервером. Проверьте интернет или VPN."
        for n, m in enumerate(models):
            try:
                req = urllib.request.Request(base + "/chat/completions", json.dumps({"model": m, "messages": msgs}).encode(),
                    {"Content-Type": "application/json", "Authorization": "Bearer " + self.c["key"]})
                out = json.load(urllib.request.urlopen(req, timeout=30))["choices"][0]["message"]["content"]; self.remember("log", "assistant", out); break
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "ignore")
                if e.code in (500, 503, 429, 404): out = "Сервер перегружен или лимит исчерпан. Попробуйте позже."; continue
                out = "Ваш регион не поддерживается. Смените страну в VPN." if "location is not supported" in body else f"Ошибка {e.code}: {body[:300]}"; break
            except Exception: continue
        self.root.after(0, lambda: (self.add(out, "bot"), self.status.config(text="")))

    def voice(self): self.entry.focus_set(); keyboard.send("windows+h")
    def new_chat(self): self.c["log"] = []; self.save(); self.chat.config(state="normal"); self.chat.delete("1.0", "end"); self.chat.config(state="disabled")

    def history(self):
        w = tk.Toplevel(self.root); w.title("История запросов"); w.attributes("-topmost", True)
        lb = tk.Listbox(w, width=70, height=14); lb.pack(padx=8, pady=8)
        items = [m["content"] for m in self.c["asked"]][::-1]
        for i in items: lb.insert("end", i)
        lb.bind("<Double-Button-1>", lambda e: (self.entry.insert(0, items[lb.curselection()[0]]), w.destroy(), self.entry.focus_set()))

    def settings(self):
        w = tk.Toplevel(self.root); w.title("Настройки"); w.attributes("-topmost", True); w.after(150, w.focus_force)
        nb = ttk.Notebook(w); nb.pack(padx=8, pady=8); tabs = [tk.Frame(nb, padx=8, pady=8) for _ in range(4)]
        for f, t in zip(tabs, ("Подключение", "Цвета", "Положение", "Вид")): nb.add(f, text=t)
        es = {}; show = tk.BooleanVar()
        for k, t in (("url", "Адрес API"), ("model", "Модель"), ("key", "API-ключ"), ("hotkey", "Горячая клавиша (Copilot: windows+shift+f23)")):
            tk.Label(tabs[0], text=t).pack(anchor="w"); es[k] = tk.Entry(tabs[0], width=58, show="*" if k == "key" else ""); es[k].insert(0, self.c[k]); es[k].pack(pady=2); paste_fix(es[k])
        def clip(): es["key"].delete(0, "end"); es["key"].insert(0, self.root.clipboard_get().strip())
        tk.Button(tabs[0], text="Вставить ключ из буфера обмена", command=clip).pack(anchor="w", pady=4)
        tk.Checkbutton(tabs[0], text="Показать ключ", variable=show, command=lambda: es["key"].config(show="" if show.get() else "*")).pack(anchor="w")
        tk.Button(tabs[0], text="Выйти из программы", command=lambda: os._exit(0)).pack(anchor="w", pady=8)
        sw = {}
        def pick(k):
            rgb, hx = colorchooser.askcolor(self.c[k] if self.c[k] != "auto" else "#4285f4", parent=w, title="Выбор цвета")
            if hx: self.c[k] = hx; sw[k].config(bg=hx, text=hx); self.theme()
        for k, t in COLORS:
            r_ = tk.Frame(tabs[1]); r_.pack(fill="x", pady=2); tk.Label(r_, text=t, width=22, anchor="w").pack(side="left")
            sw[k] = tk.Button(r_, text=self.c[k], width=12, bg=self.c[k] if self.c[k] != "auto" else "#cccccc", command=lambda k=k: pick(k)); sw[k].pack(side="left")
        def preset(v):
            self.c.update(dict(zip(("bg", "field", "fg", "accent"), v)))
            for k in ("bg", "field", "fg", "accent"): sw[k].config(bg=self.c[k], text=self.c[k])
            self.theme()
        pr = tk.Frame(tabs[1]); pr.pack(pady=8)
        for n, v in PRESETS.items(): tk.Button(pr, text=n, command=lambda v=v: preset(v)).pack(side="left", padx=3)
        tk.Button(tabs[1], text="Шарик: переливается", command=lambda: (self.c.update(orb="auto"), sw["orb"].config(text="auto", bg="#cccccc"))).pack()
        def scale(tab, k, t, a, b):
            tk.Label(tab, text=t).pack(anchor="w"); sl = tk.Scale(tab, from_=a, to=b, orient="horizontal", length=380, command=lambda v, k=k: (self.c.__setitem__(k, int(v)), self.live()))
            sl.set(self.c[k]); sl.pack()
        pos = tk.StringVar(value=self.c["pos"]); pf = tk.Frame(tabs[2]); pf.pack()
        for v, t in (("top", "Сверху"), ("left", "Слева"), ("center", "По центру"), ("right", "Справа"), ("bottom", "Снизу")):
            tk.Radiobutton(pf, text=t, variable=pos, value=v, command=lambda: (self.c.update(pos=pos.get()), self.live())).pack(side="left")
        for k, t, a, b in (("wpct", "Ширина, % экрана", 25, 100), ("hpct", "Высота, % экрана", 15, 80), ("dx", "Сдвиг по горизонтали", -800, 800), ("dy", "Сдвиг по вертикали", -500, 500)): scale(tabs[2], k, t, a, b)
        scale(tabs[3], "alpha", "Прозрачность, %", 40, 100); scale(tabs[3], "fsize", "Размер шрифта", 9, 22)
        for k, t in (("orb_on", "Показывать шарик"), ("anim", "Анимации"), ("solid", "Однотонная полоса вместо радуги"), ("autohide", "Скрывать при потере фокуса")):
            v = tk.BooleanVar(value=self.c[k]); tk.Checkbutton(tabs[3], text=t, variable=v, command=lambda k=k, v=v: (self.c.__setitem__(k, v.get()), self.theme())).pack(anchor="w")
        def ok():
            self.c.update({k: e.get().strip() for k, e in es.items()}); self.save(); self.bind_key(); self.theme(); w.destroy()
        tk.Button(w, text="Сохранить", command=ok, width=20).pack(pady=(0, 8)); self.live()

    def live(self):
        self.place(); self.theme(); self.root.deiconify(); self.root.lift(); self.visible = True

    def media(self, vk): ctypes.windll.user32.keybd_event(vk, 0, 0, 0); ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    def wheel(self, e): self.media(0xAF if e.delta > 0 else 0xAE)
    def tap(self, e):
        self.taps += 1; self.root.after(350, self.fire) if self.taps == 1 else None
    def fire(self): self.media({1: 0xB3, 2: 0xB0}.get(self.taps, 0xB1)); self.taps = 0

if __name__ == "__main__":
    App().root.mainloop()
