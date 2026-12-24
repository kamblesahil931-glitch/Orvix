import os
import json
import datetime
import threading
from pathlib import Path

import requests
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.utils import get_color_from_hex

API_URL = "http://127.0.0.1:8080/v1/chat/completions"
API_KEY = "offline-local"
MODEL = "local-model"

SYSTEM_PROMPT = (
    "You are ORVIX, a helpful offline personal AI on Android. "
    "You can check the local time and manage text files only inside the app's "
    "private ORVIX folder. Never claim to execute Python or shell commands. "
    "Ask before overwriting an existing file."
)

TOOLS = [
    {"type": "function", "function": {"name": "get_current_time", "description": "Get current local date and time", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "list_files", "description": "List files in the ORVIX files folder", "parameters": {"type": "object", "properties": {"directory": {"type": "string", "description": "Optional subfolder name"}}}}},
    {"type": "function", "function": {"name": "read_file", "description": "Read a UTF-8 text file in the ORVIX files folder", "parameters": {"type": "object", "properties": {"filepath": {"type": "string"}}, "required": ["filepath"]}}},
    {"type": "function", "function": {"name": "write_file", "description": "Create or update a UTF-8 text file in the ORVIX files folder", "parameters": {"type": "object", "properties": {"filepath": {"type": "string"}, "content": {"type": "string"}}, "required": ["filepath", "content"]}}}
]

class OrvixApp(App):
    def build(self):
        self.title = "ORVIX"
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.base_dir = Path(self.user_data_dir) / "ORVIX_Files"
        self.base_dir.mkdir(parents=True, exist_ok=True)

        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        root.canvas.before.clear()
        with root.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*get_color_from_hex("#F7FCFC"))
            self.bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._update_bg, size=self._update_bg)

        header = BoxLayout(size_hint_y=None, height=dp(54), padding=(dp(8), 0))
        title = Label(text="ORVIX", bold=True, font_size="25sp", color=get_color_from_hex("#087F8C"), halign="left", valign="middle")
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        subtitle = Label(text="OFFLINE PERSONAL AI", font_size="10sp", color=get_color_from_hex("#52777A"), size_hint_x=None, width=dp(145))
        header.add_widget(title)
        header.add_widget(subtitle)
        root.add_widget(header)

        self.chat = GridLayout(cols=1, spacing=dp(8), size_hint_y=None, padding=dp(6))
        self.chat.bind(minimum_height=self.chat.setter("height"))
        scroll = ScrollView(do_scroll_x=False)
        scroll.add_widget(self.chat)
        root.add_widget(scroll)
        self.scroll = scroll

        bottom = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(6))
        self.entry = TextInput(hint_text="Message ORVIX...", multiline=False, size_hint_x=1, background_normal="", background_active="", background_color=get_color_from_hex("#FFFFFF"), foreground_color=get_color_from_hex("#17383B"), cursor_color=get_color_from_hex("#0796A5"), padding=(dp(12), dp(15)))
        self.entry.bind(on_text_validate=lambda *_: self.send_message())
        send = Button(text="Send", size_hint_x=None, width=dp(76), background_normal="", background_color=get_color_from_hex("#0796A5"), color=(1, 1, 1, 1), bold=True)
        send.bind(on_release=lambda *_: self.send_message())
        bottom.add_widget(self.entry)
        bottom.add_widget(send)
        root.add_widget(bottom)

        actions = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        clear = Button(text="Clear chat", background_normal="", background_color=get_color_from_hex("#DCEFF0"), color=get_color_from_hex("#15565D"))
        clear.bind(on_release=lambda *_: self.clear_chat())
        folder = Button(text="My files", background_normal="", background_color=get_color_from_hex("#DCEFF0"), color=get_color_from_hex("#15565D"))
        folder.bind(on_release=lambda *_: self.add_message("system", "Your private files folder is ready. ORVIX can manage text files inside it."))
        actions.add_widget(clear)
        actions.add_widget(folder)
        root.add_widget(actions)

        self.add_message("assistant", "Hello! I'm ORVIX. Start llama-server in Termux, then chat with me. I can check the time and manage text files in my private app folder.")
        return root

    def _update_bg(self, instance, value):
        self.bg.pos = instance.pos
        self.bg.size = instance.size

    def add_message(self, role, text):
        color = "#087F8C" if role == "assistant" else ("#24464A" if role == "user" else "#8A5A16")
        prefix = "ORVIX" if role == "assistant" else ("YOU" if role == "user" else "INFO")
        card = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(4))
        name = Label(text=prefix, bold=True, font_size="11sp", color=get_color_from_hex(color), size_hint_y=None, height=dp(18), halign="left")
        name.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        body = Label(text=str(text), color=get_color_from_hex("#17383B"), font_size="14sp", size_hint_y=None, halign="left", valign="top")
        body.bind(width=lambda inst, val: setattr(inst, "text_size", (val, None)))
        body.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1]))
        card.add_widget(name)
        card.add_widget(body)
        card.height = dp(34) + body.height
        self.chat.add_widget(card)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.1)

    def clear_chat(self):
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.chat.clear_widgets()
        self.add_message("system", "Chat memory cleared.")

    def safe_path(self, name):
        candidate = (self.base_dir / name).resolve()
        base = self.base_dir.resolve()
        if candidate != base and base not in candidate.parents:
            raise ValueError("Access denied: files must stay inside the ORVIX files folder.")
        return candidate

    def run_tool(self, name, args):
        if name == "get_current_time":
            return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if name == "list_files":
            sub = args.get("directory", ".") or "."
            folder = self.safe_path(sub)
            if not folder.exists():
                return "Folder does not exist."
            if not folder.is_dir():
                return "That path is not a folder."
            items = sorted(p.name + ("/" if p.is_dir() else "") for p in folder.iterdir())
            return "\n".join(items) if items else "Folder is empty."
        if name == "read_file":
            path = self.safe_path(args["filepath"])
            if not path.is_file():
                return "File not found."
            if path.stat().st_size > 200000:
                return "File is too large to read (200 KB limit)."
            return path.read_text(encoding="utf-8")
        if name == "write_file":
            path = self.safe_path(args["filepath"])
            content = str(args["content"])
            if len(content.encode("utf-8")) > 100000:
                return "Content too large (100 KB limit)."
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            return "Saved successfully inside the ORVIX files folder as " + str(args["filepath"])
        return "Unknown tool."

    def send_message(self):
        prompt = self.entry.text.strip()
        if not prompt:
            return
        self.entry.text = ""
        self.add_message("user", prompt)
        self.messages.append({"role": "user", "content": prompt})
        self.add_message("system", "Thinking...")
        threading.Thread(target=self.call_ai, daemon=True).start()

    def call_ai(self):
        try:
            payload = {"model": MODEL, "messages": self.messages, "tools": TOOLS, "tool_choice": "auto", "temperature": 0.7}
            response = requests.post(API_URL, headers={"Authorization": "Bearer " + API_KEY, "Content-Type": "application/json"}, json=payload, timeout=120)
            response.raise_for_status()
            data = response.json()
            msg = data["choices"][0]["message"]
            self.messages.append(msg)
            if msg.get("tool_calls"):
                for call in msg["tool_calls"]:
                    fname = call["function"]["name"]
                    args = json.loads(call["function"].get("arguments") or "{}")
                    result = self.run_tool(fname, args)
                    self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": str(result)})
                payload = {"model": MODEL, "messages": self.messages, "temperature": 0.7}
                response = requests.post(API_URL, headers={"Authorization": "Bearer " + API_KEY, "Content-Type": "application/json"}, json=payload, timeout=120)
                response.raise_for_status()
                msg = response.json()["choices"][0]["message"]
            reply = msg.get("content") or "I couldn't produce a text response."
            self.messages.append({"role": "assistant", "content": reply})
            Clock.schedule_once(lambda *_: self.add_message("assistant", reply))
        except Exception as exc:
            error = "Cannot connect to the local AI server. Start llama-server in Termux at 127.0.0.1:8080. Details: " + str(exc)
            Clock.schedule_once(lambda *_: self.add_message("system", error))

if __name__ == "__main__":
    OrvixApp().run()
