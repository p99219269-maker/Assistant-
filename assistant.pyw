import base64, colorsys, ctypes, io, json, os, re, threading, time, tkinter as tk, urllib.request, webbrowser
from PIL import ImageGrab
import keyboard

try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass

CFG = os.path.join(os.environ.get("APPDATA", "."), "my_assistant.json")
DEF = {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.5-flash-lite",
       "key": "", "hotkey": "windows+shift+f23", "log": [], "asked": []}
BG, FIELD, FG, BLUE = "#1f1f23", "#2e2f33", "#ffffff", "#4285f4"

def load():
    try: return {**DEF, **json.load(open(CFG, encoding="utf-8"))}
    except Exception: return dict(DEF)

class App:
    def __init__(self):
        self.c = load(); self.shot = None; self.visible = False; self.taps = 0; self.phase = 0.0
        r = self.root = tk.Tk(); r.withdraw(); r.overrideredirect(True); r.attributes("-topmost", True); r.configure(bg=BG)
        self.bar = tk.Canvas(r, height=5, bg=BG, highlightthickness=0); self.bar.pack(fill="x", padx=12, pady=(8, 4))
        self.segs = [self.bar.create_rectangle(0, 0, 0, 5, width=0) for _ in range(48)]
        top = tk.Frame(r, bg=BG); top.pack(fill="x", padx=12)
        self.orb = tk.Canvas(top, width=44, height=44, bg=BG, highlightthickness=0); self.orb.pack(side="left")
        self.body = self.orb.create_oval(4, 4, 40, 40, width=0)
        for x in (16, 28): self.orb.create_oval(x - 2, 17, x + 2, 25, fill="white", width=0)
        self.orb.bind("<Button-1>", self.tap); self.orb.bind("<MouseWheel>", self.wheel)
        self.status = tk.Label(top, text="", bg=BG, fg="#9aa0a6", anchor="w"); self.status.pack(side="left", padx=8, fill="x", expand=True)
        for t, f in (("Закрыть", self.hide), ("Настройки", self.settings), ("Новый", self.new_chat), ("История", self.history)):
            tk.Button(top, text=t, command=f, bg=FIELD, fg=FG, relief="flat", padx=8).pack(side="right", padx=3)
        self.chat = tk.Text(r, bg=BG, fg=FG, relief="flat", wrap="word", font=("Segoe UI", 11), state="disabled", height=6, cursor="arrow")
        self.chat.pack(fill="both", expand=True, padx=12, pady=6)
        self.chat.tag_config("me", foreground="#8ab4f8", spacing1=6); self.chat.tag_config("bot", spacing1=6)
        self.chat.tag_config("link", foreground="#8ab4f8", underline=True)
        row = tk.Frame(r, bg=BG); row.pack(fill="x", padx=12, pady=(0, 10))
        self.entry = tk.Entry(row, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=("Segoe UI", 12))
        self.entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 6))
        tk.Button(row, text="Голос", command=self.voice, bg=FIELD, fg=FG, relief="flat", padx=10).pack(side="left", padx=3)
        tk.Button(row, text="Отправить", command=self.send, bg=BLUE, fg=FG, relief="flat", padx=10).pack(side="left")
        self.entry.bind("<Return>", lambda e: self.send()); r.bind("<Escape>", lambda e: self.hide())
        for m in self.c["log"]: self.add(m["content"], "me" if m["role"] == "user" else "bot")
        self.animate(); self.bind_key()
        if not self.c["key"]: r.after(500, lambda: (self.invoke(), self.settings()))

    def bind_key(self):
        try:
            keyboard.unhook_all_hotkeys()
        except AttributeError:
            pass
        hk = self.c.get("hotkey", "ctrl+alt+space")
        try: keyboard.add_hotkey(hk, lambda: self.root.after(0, self.invoke), suppress=hk != "ctrl+alt+space")
        except Exception: pass

    def animate(self):
        if self.visible:
            self.phase = (self.phase + 0.02) % 1; w = max(self.bar.winfo_width(), 48); n = len(self.segs)
            for i, s in enumerate(self.segs):
                col = "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hsv_to_rgb((self.phase + i / n * 0.6) % 1, 0.75, 1))
                self.bar.coords(s, w * i / n, 0, w * (i + 1) / n + 1, 5); self.bar.itemconfig(s, fill=col)
            self.orb.itemconfig(self.body, fill="#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hsv_to_rgb(self.phase, 0.7, 1)))
        self.root.after(60, self.animate)

    def invoke(self):
        if self.visible: return self.hide()
        self.root.withdraw(); self.root.update(); time.sleep(0.15)
        try:
            img = ImageGrab.grab(); img.thumbnail((1280, 1280)); b = io.BytesIO(); img.convert("RGB").save(b, "JPEG", quality=70)
            self.shot = base64.b64encode(b.getvalue()).decode()
        except Exception: self.shot = None
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(sw, 980), max(sh // 4, 300)
        self.root.geometry(f"{w}x{h}+{(sw - w) // 2}+{sh - h - 48}"); self.root.deiconify(); self.root.lift()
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
                   w = tk.Toplevel(self.root); w.title("Настройки"); w.attributes("-topmost", True); es = {}
                   menu = tk.Menu(w, tearoff=0)
                   for lbl, ev in [("Вставить", "<<Paste>>"), ("Копировать", "<<Copy>>"), ("Вырезать", "<<Cut>>"), ("Выделить всё", "<<SelectAll>>")]:
                       menu.add_command(label=lbl, command=lambda e=ev: w.focus_get().event_generate(e))
       
               def bind_io(widget):
                   def on_key(e):
                       if e.state & 4:
                           if e.keycode == 86: widget.event_generate("<<Paste>>"); return "break"
                           if e.keycode == 67: widget.event_generate("<<Copy>>"); return "break"
                           if e.keycode == 88: widget.event_generate("<<Cut>>"); return "break"
                           if e.keycode == 65: widget.event_generate("<<SelectAll>>"); return "break"
                   widget.bind("<KeyPress>", on_key)
                   widget.bind("<Button-3>", lambda e: (widget.focus_set(), menu.tk_popup(e.x_root, e.y_root)))
       
               for k, t in (("url", "Адрес API"), ("model", "Модель"), ("key", "API-ключ"), ("hotkey", "Горячая клавиша (Copilot: windows+shift+f23)")):
                   tk.Label(w, text=t).pack(anchor="w", padx=8)
                   es[k] = tk.Entry(w, width=60)
                   es[k].insert(0, self.c[k]); es[k].pack(padx=8, pady=2)
                   bind_io(es[k])
       
               def ok():
                   self.c.update({k: e.get().strip() for k, e in es.items()}); self.save(); self.bind_key(); w.destroy()
               tk.Button(w, text="Сохранить", command=ok).pack(pady=6); tk.Button(w, text="Выйти из программы", command=lambda: os._exit(0)).pack(pady=(0, 8))
       
       
           def media(self, vk): ctypes.windll.user32.keybd_event(vk, 0, 0, 0); ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
           def wheel(self, e): self.media(0xAF if e.delta > 0 else 0xAE)
           def tap(self, e):
               self.taps += 1; self.root.after(350, self.fire) if self.taps == 1 else None
           def fire(self): self.media({1: 0xB3, 2: 0xB0}.get(self.taps, 0xB1)); self.taps = 0

if __name__ == "__main__":
    App().root.mainloop()
