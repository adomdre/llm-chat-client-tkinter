"""
LLM Chat Client - Tkinter GUI
A customizable chat interface for Claude AI
Requirements: pip install anthropic python-dotenv pillow
"""

import os
import sys
import threading
import json
import uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from tkinter import scrolledtext
from datetime import datetime

from dotenv import load_dotenv
from anthropic import Anthropic

# Optional logo support
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False

APP_TITLE = "LLM Chat Client"
MODEL = "claude-sonnet-4-20250514"

# Sampling controls (choose ONE: set the other to None)
DEFAULT_TEMPERATURE = 0.9
DEFAULT_TOP_P = None

# Current settings (will be loaded from file)
current_temperature = DEFAULT_TEMPERATURE
current_top_p = DEFAULT_TOP_P
current_sampling_mode = "temperature"  # "temperature" or "top_p"

def _sanitize_sampling(temperature=None, top_p=None):
    """Clamp to valid ranges and enforce Anthropic rule: only one of temperature/top_p."""
    def clamp(x, lo, hi):
        try:
            return max(lo, min(hi, float(x)))
        except Exception:
            return None
    t = clamp(temperature, 0.0, 1.0) if temperature is not None else None
    p = clamp(top_p, 0.0, 1.0) if top_p is not None else None
    # If both provided, prefer temperature and drop top_p
    if t is not None and p is not None:
        p = None
    return t, p

# Color scheme - customize to your preference
COLORS = {
    "bg":           "#0E1F3F",
    "text":         "#F8FAFC",
    "muted":        "#A5B4FC",
    "border":       "#1F2A44",
    "accent":       "#3B82F6",
    "accent_hover": "#60A5FA",
    "cursor":       "#93C5FD",
    "selection_bg": "#2563EB",
    "panel":        "#0E1F3F",
    "panel_high":   "#0E1F3F",
    "user_bubble":  "#153E75",
    "bot_bubble":   "#0E1F3F",
    "entry_bg":     "#0B1426",
    "chat_area":    "#0A1426",
    "button_disabled": "#1F2A44",
}

FONT_MAIN = ("SF Pro Text", 12)
FONT_SUB = ("SF Pro Text", 11)
FONT_H1 = ("SF Pro Text", 16, "bold")

# Default system prompt - customize this for your use case
SYSTEM_PROMPT = """You are a helpful AI assistant. Provide clear, concise, and accurate responses."""

messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# Conversation storage
CONVERSATIONS_DIR = Path.home() / ".llm_chat_conversations"
CONVERSATIONS_DIR.mkdir(exist_ok=True)

current_conversation_id = None
current_conversation_title = "New Chat"

# Settings storage
SETTINGS_FILE = Path.home() / ".llm_chat_settings.json"

def load_settings() -> None:
    """Load settings from disk."""
    global current_temperature, current_top_p, current_sampling_mode
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r") as f:
                settings = json.load(f)
                current_temperature = settings.get("temperature", DEFAULT_TEMPERATURE)
                current_top_p = settings.get("top_p", DEFAULT_TOP_P)
                current_sampling_mode = settings.get("sampling_mode", "temperature")
        except Exception:
            pass

def save_settings() -> None:
    """Save settings to disk."""
    settings = {
        "temperature": current_temperature,
        "top_p": current_top_p,
        "sampling_mode": current_sampling_mode
    }
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)

def generate_conversation_id():
    """Generate a unique conversation ID."""
    return str(uuid.uuid4())

def get_conversation_title(msgs):
    """Generate a title from the first user message."""
    for msg in msgs:
        if msg.get("role") == "user":
            content = msg.get("content", "")
            # Take first 40 chars
            title = content[:40].strip()
            if len(content) > 40:
                title += "..."
            return title or "New Chat"
    return "New Chat"

def save_conversation(conv_id: str, title: str, msgs: list) -> None:
    """Save a conversation to disk."""
    if not conv_id:
        return
    filepath = CONVERSATIONS_DIR / f"{conv_id}.json"
    data = {
        "id": conv_id,
        "title": title,
        "messages": msgs,
        "timestamp": datetime.now().isoformat()
    }
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def load_conversation(conv_id):
    """Load a conversation from disk."""
    filepath = CONVERSATIONS_DIR / f"{conv_id}.json"
    if not filepath.exists():
        return None
    with open(filepath, "r") as f:
        return json.load(f)

def list_conversations():
    """List all saved conversations, sorted by timestamp."""
    conversations = []
    for filepath in CONVERSATIONS_DIR.glob("*.json"):
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
                conversations.append(data)
        except Exception:
            continue
    # Sort by timestamp, newest first
    conversations.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return conversations

def delete_conversation(conv_id: str) -> None:
    """Delete a conversation from disk."""
    filepath = CONVERSATIONS_DIR / f"{conv_id}.json"
    if filepath.exists():
        filepath.unlink()

def show_settings_dialog() -> None:
    """Show the settings dialog for adjusting model parameters."""
    global current_temperature, current_top_p, current_sampling_mode

    dialog = tk.Toplevel(root)
    dialog.title("Settings")
    dialog.geometry("450x350")
    dialog.configure(bg=COLORS["panel"])
    dialog.resizable(False, False)

    # Center the dialog
    dialog.transient(root)
    dialog.grab_set()

    # Main frame
    main_frame = tk.Frame(dialog, bg=COLORS["panel"])
    main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

    # Title
    dialog_title = tk.Label(main_frame, text="Model Settings", bg=COLORS["panel"],
                            fg=COLORS["text"], font=FONT_H1)
    dialog_title.pack(pady=(0, 20))

    # Sampling mode selection
    mode_frame = tk.Frame(main_frame, bg=COLORS["panel"])
    mode_frame.pack(fill=tk.X, pady=(0, 15))

    mode_label = tk.Label(mode_frame, text="Sampling Mode:", bg=COLORS["panel"],
                          fg=COLORS["text"], font=FONT_MAIN)
    mode_label.pack(anchor="w", pady=(0, 5))

    mode_var = tk.StringVar(value=current_sampling_mode)

    mode_temp = tk.Radiobutton(mode_frame, text="Temperature (Randomness)", variable=mode_var,
                               value="temperature", bg=COLORS["panel"], fg=COLORS["text"],
                               selectcolor=COLORS["user_bubble"], activebackground=COLORS["panel"],
                               activeforeground=COLORS["text"], font=FONT_MAIN)
    mode_temp.pack(anchor="w")

    mode_top_p = tk.Radiobutton(mode_frame, text="Top P (Nucleus Sampling)", variable=mode_var,
                                value="top_p", bg=COLORS["panel"], fg=COLORS["text"],
                                selectcolor=COLORS["user_bubble"], activebackground=COLORS["panel"],
                                activeforeground=COLORS["text"], font=FONT_MAIN)
    mode_top_p.pack(anchor="w")

    # Temperature slider
    temp_frame = tk.Frame(main_frame, bg=COLORS["panel"])
    temp_frame.pack(fill=tk.X, pady=(10, 10))

    temp_label = tk.Label(temp_frame, text=f"Temperature: {current_temperature:.2f}",
                         bg=COLORS["panel"], fg=COLORS["text"], font=FONT_MAIN)
    temp_label.pack(anchor="w")

    temp_desc = tk.Label(temp_frame, text="Higher = more creative/random (0.0 - 1.0)",
                        bg=COLORS["panel"], fg=COLORS["muted"], font=FONT_SUB)
    temp_desc.pack(anchor="w")

    temp_slider = tk.Scale(temp_frame, from_=0, to=1, resolution=0.01, orient=tk.HORIZONTAL,
                          bg=COLORS["panel"], fg=COLORS["text"], troughcolor=COLORS["entry_bg"],
                          activebackground=COLORS["accent"], highlightthickness=0,
                          font=FONT_SUB, length=380)
    temp_slider.set(current_temperature)
    temp_slider.pack(fill=tk.X, pady=(5, 0))

    def update_temp_label(val):
        temp_label.config(text=f"Temperature: {float(val):.2f}")

    temp_slider.config(command=update_temp_label)

    # Top P slider
    top_p_frame = tk.Frame(main_frame, bg=COLORS["panel"])
    top_p_frame.pack(fill=tk.X, pady=(10, 10))

    top_p_val = current_top_p if current_top_p is not None else 0.9
    top_p_label = tk.Label(top_p_frame, text=f"Top P: {top_p_val:.2f}",
                          bg=COLORS["panel"], fg=COLORS["text"], font=FONT_MAIN)
    top_p_label.pack(anchor="w")

    top_p_desc = tk.Label(top_p_frame, text="Higher = more diverse responses (0.0 - 1.0)",
                         bg=COLORS["panel"], fg=COLORS["muted"], font=FONT_SUB)
    top_p_desc.pack(anchor="w")

    top_p_slider = tk.Scale(top_p_frame, from_=0, to=1, resolution=0.01, orient=tk.HORIZONTAL,
                           bg=COLORS["panel"], fg=COLORS["text"], troughcolor=COLORS["entry_bg"],
                           activebackground=COLORS["accent"], highlightthickness=0,
                           font=FONT_SUB, length=380)
    top_p_slider.set(top_p_val)
    top_p_slider.pack(fill=tk.X, pady=(5, 0))

    def update_top_p_label(val):
        top_p_label.config(text=f"Top P: {float(val):.2f}")

    top_p_slider.config(command=update_top_p_label)

    # Buttons
    button_frame = tk.Frame(main_frame, bg=COLORS["panel"])
    button_frame.pack(pady=(20, 0))

    def apply_settings():
        global current_temperature, current_top_p, current_sampling_mode
        current_sampling_mode = mode_var.get()
        current_temperature = temp_slider.get()
        current_top_p = top_p_slider.get()
        save_settings()
        dialog.destroy()
        messagebox.showinfo("Settings Saved", "Model settings have been updated!")

    def cancel():
        dialog.destroy()

    apply_btn = ttk.Button(button_frame, text="Apply", style="Accent.TButton", command=apply_settings)
    apply_btn.pack(side=tk.LEFT, padx=(0, 10))

    cancel_btn = ttk.Button(button_frame, text="Cancel", style="Accent.TButton", command=cancel)
    cancel_btn.pack(side=tk.LEFT)

def load_api_key() -> str:
    """Load API key from environment or prompt user."""
    candidates = [
        Path.home() / ".llm_chat.env",
        Path.cwd() / ".env",
        Path(getattr(sys, "_MEIPASS", Path.cwd())) / ".env",
    ]
    for p in candidates:
        if p.exists():
            load_dotenv(p)
            break
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return key
    try:
        entered = simpledialog.askstring(
            "API Key Required",
            "Enter your ANTHROPIC_API_KEY (it will be saved to ~/.llm_chat.env):",
            show="*",
        )
    except Exception:
        entered = None
    if entered and entered.strip():
        (Path.home() / ".llm_chat.env").write_text(f"ANTHROPIC_API_KEY={entered.strip()}\n")
        os.environ["ANTHROPIC_API_KEY"] = entered.strip()
        return entered.strip()
    messagebox.showerror(
        "Missing API Key",
        "ANTHROPIC_API_KEY not found.\n\nAdd it to ~/.llm_chat.env or create a .env file, then relaunch.",
    )
    sys.exit(1)

API_KEY = load_api_key()
client = Anthropic(api_key=API_KEY)

def _create_args(model_name: str, system: str, convo):
    """Build kwargs for messages.create, passing only one of temperature/top_p."""
    temp = current_temperature if current_sampling_mode == "temperature" else None
    top_p_val = current_top_p if current_sampling_mode == "top_p" else None
    t, p = _sanitize_sampling(temp, top_p_val)
    kwargs = dict(model=model_name, system=system, messages=convo, max_tokens=4096)
    if t is not None:
        kwargs["temperature"] = t
    elif p is not None:
        kwargs["top_p"] = p
    return kwargs

def ask_llm(user_text: str) -> str:
    """Send a message to the LLM and get a response."""
    messages.append({"role": "user", "content": user_text})
    system = "\n".join([m["content"] for m in messages if m["role"] == "system"]) or SYSTEM_PROMPT
    convo = [m for m in messages if m["role"] in ("user", "assistant")]

    def _call(model_name: str):
        return client.messages.create(**_create_args(model_name, system, convo))

    try:
        resp = _call(MODEL)
        out = "".join(b.text for b in getattr(resp, "content", []) if getattr(b, "type", None) == "text")
        if not out:
            out = ""
    except Exception:
        try:
            resp = _call("claude-sonnet-4-5")
            out = "".join(b.text for b in getattr(resp, "content", []) if getattr(b, "type", None) == "text")
            out = out or "(Empty response)"
        except Exception as e:
            out = f"(API error: {type(e).__name__}: {e})"
    messages.append({"role": "assistant", "content": out})
    return out.strip()

def apply_styles(root: tk.Tk):
    """Apply custom styles to the application."""
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", background=COLORS["panel"], foreground=COLORS["text"])
    style.configure("Root.TFrame", background=COLORS["panel"])
    style.configure("Title.TLabel", background=COLORS["panel"], foreground=COLORS["text"], font=FONT_H1)
    style.configure("Sub.TLabel", background=COLORS["panel"], foreground=COLORS["muted"], font=FONT_SUB)
    style.configure("Glass.TFrame", background=COLORS["panel"], borderwidth=0)
    style.configure("Inset.TFrame", background=COLORS["panel"], borderwidth=0)
    style.configure("Accent.TButton",
                    padding=(14, 8),
                    font=("SF Pro Text", 12, "bold"),
                    background=COLORS["accent"],
                    foreground="#0A1222",
                    borderwidth=0,
                    relief=tk.FLAT)
    style.map("Accent.TButton",
              background=[("active", COLORS["accent_hover"]),
                         ("disabled", COLORS["button_disabled"]),
                         ("!disabled", COLORS["accent"])],
              foreground=[("disabled", COLORS["muted"]),
                         ("!disabled", "#0A1222")])
    style.configure("TEntry",
                    fieldbackground=COLORS["entry_bg"],
                    foreground=COLORS["text"],
                    insertcolor=COLORS["cursor"])
    style.map("TEntry",
              fieldbackground=[("focus", COLORS["entry_bg"])])

    style.layout("Vertical.TScrollbar",
                 [('Vertical.Scrollbar.trough',
                   {'children': [('Vertical.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})],
                    'sticky': 'ns'})])
    style.configure("Vertical.TScrollbar",
                    background=COLORS["panel"],
                    arrowcolor=COLORS["muted"])
    root.configure(bg=COLORS["bg"])

# ---- UI Setup ----
root = tk.Tk()
root.title(APP_TITLE)
root.minsize(820, 520)
root.geometry("980x640")
root.attributes("-alpha", 0.98)
root.configure(bg=COLORS["bg"])
apply_styles(root)

main = ttk.Frame(root, style="Glass.TFrame")
main.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)

# Main layout with sidebar and chat area
main_container = ttk.Frame(main, style="Glass.TFrame")
main_container.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

# Sidebar for conversation history
sidebar = tk.Frame(main_container, bg=COLORS["panel"], width=250, borderwidth=1,
                   relief=tk.FLAT, highlightthickness=1, highlightbackground=COLORS["border"])
sidebar.pack(side=tk.LEFT, fill=tk.BOTH, padx=(0, 8), pady=0)
sidebar.pack_propagate(False)

# Sidebar header
sidebar_header = tk.Frame(sidebar, bg=COLORS["panel"], height=60)
sidebar_header.pack(fill=tk.X, padx=8, pady=8)
sidebar_header.pack_propagate(False)

new_chat_btn = ttk.Button(sidebar_header, text="+ New Chat", style="Accent.TButton")
new_chat_btn.pack(fill=tk.X, pady=(0, 4))

sidebar_title = tk.Label(sidebar_header, text="Chat History", bg=COLORS["panel"],
                         fg=COLORS["text"], font=("SF Pro Text", 11, "bold"))
sidebar_title.pack(anchor="w", pady=(4, 0))

# Conversation list with scrollbar
list_frame = tk.Frame(sidebar, bg=COLORS["panel"])
list_frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

conv_canvas = tk.Canvas(list_frame, bg=COLORS["panel"], highlightthickness=0, borderwidth=0)
conv_scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=conv_canvas.yview)
conv_list_frame = tk.Frame(conv_canvas, bg=COLORS["panel"])

conv_list_frame.bind(
    "<Configure>",
    lambda _: conv_canvas.configure(scrollregion=conv_canvas.bbox("all"))
)

conv_canvas.create_window((0, 0), window=conv_list_frame, anchor="nw", width=230)
conv_canvas.configure(yscrollcommand=conv_scrollbar.set)

# Mouse wheel scrolling
def on_mousewheel(event):
    conv_canvas.yview_scroll(int(-1*(event.delta/120)), "units")

conv_canvas.bind_all("<MouseWheel>", on_mousewheel)

conv_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
conv_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

# Chat area
inner = ttk.Frame(main_container, style="Inset.TFrame")
inner.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

header = ttk.Frame(inner, style="Inset.TFrame")
header.pack(fill=tk.X, padx=4, pady=(4, 12))

# Title block
title_block = ttk.Frame(header, style="Inset.TFrame")
title_block.pack(side=tk.LEFT)
title = ttk.Label(title_block, text="LLM Chat Client", style="Title.TLabel")
title.pack(anchor="w")
sub = ttk.Label(title_block, text="Powered by Claude AI", style="Sub.TLabel")
sub.pack(anchor="w")

# Settings button (top right)
settings_btn = ttk.Button(header, text="Settings", style="Accent.TButton",
                         command=show_settings_dialog)
settings_btn.pack(side=tk.RIGHT, padx=(10, 0))

# Chat display area
chat_card = ttk.Frame(inner, style="Inset.TFrame")
chat_card.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 10))

chat = scrolledtext.ScrolledText(
    chat_card,
    wrap=tk.WORD,
    bg=COLORS["chat_area"],
    fg=COLORS["text"],
    insertbackground=COLORS["cursor"],
    selectbackground=COLORS["selection_bg"],
    font=FONT_MAIN,
    borderwidth=1,
    highlightthickness=0,
    relief=tk.FLAT,
    padx=16,
    pady=16,
)
chat.pack(fill=tk.BOTH, expand=True)

chat.tag_configure("assistant", lmargin1=14, lmargin2=14, rmargin=80, spacing1=4, spacing3=12,
                   background=COLORS["bot_bubble"], foreground=COLORS["text"], wrap="word",
                   borderwidth=1, relief=tk.FLAT)
chat.tag_configure("user", lmargin1=80, lmargin2=80, rmargin=14, spacing1=4, spacing3=12,
                   background=COLORS["user_bubble"], foreground=COLORS["text"], wrap="word",
                   borderwidth=1, relief=tk.FLAT)
chat.tag_configure("meta", foreground=COLORS["muted"], font=("SF Pro Text", 10), justify="center")

# Input area
input_row = ttk.Frame(inner, style="Inset.TFrame")
input_row.pack(fill=tk.X, padx=4, pady=(0, 4))

# Multi-line text input
entry_frame = tk.Frame(input_row, bg=COLORS["entry_bg"], highlightthickness=1,
                       highlightbackground=COLORS["border"], highlightcolor=COLORS["accent"])
entry_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))

entry = tk.Text(entry_frame, font=FONT_MAIN, height=2, wrap=tk.WORD,
                bg=COLORS["entry_bg"], fg=COLORS["text"],
                insertbackground=COLORS["cursor"], selectbackground=COLORS["selection_bg"],
                borderwidth=0, highlightthickness=0, padx=8, pady=8)
entry.pack(fill=tk.BOTH, expand=True)

send_btn = ttk.Button(input_row, text="Send ↩", style="Accent.TButton")
send_btn.pack(side=tk.LEFT, padx=(0, 8))
clear_btn = ttk.Button(input_row, text="Clear", style="Accent.TButton")
clear_btn.pack(side=tk.LEFT)

PLACEHOLDER = "Type a message…"

def timestamp() -> str:
    """Get current timestamp for messages."""
    return datetime.now().strftime("%H:%M")

def get_entry_text() -> str:
    """Get text from the Text widget, stripping whitespace."""
    return entry.get("1.0", tk.END).strip()

def set_entry_text(text: str):
    """Set text in the Text widget."""
    entry.delete("1.0", tk.END)
    entry.insert("1.0", text)

def set_placeholder():
    """Set placeholder text if entry is empty."""
    if not get_entry_text():
        set_entry_text(PLACEHOLDER)
        entry.configure(foreground=COLORS["muted"])

def clear_placeholder(_=None):
    """Clear placeholder text on focus."""
    if get_entry_text() == PLACEHOLDER:
        set_entry_text("")
        entry.configure(foreground=COLORS["text"])

entry.bind("<FocusIn>", clear_placeholder)
entry.bind("<FocusOut>", lambda _: set_placeholder())
set_placeholder()

def smooth_scroll_to_end():
    """Smoothly scroll to the end of the chat."""
    chat.see(tk.END)
    chat.update_idletasks()

def insert_user(text: str):
    """Insert a user message into the chat."""
    if not text.strip():
        return
    chat.insert(tk.END, f"🧑 [{timestamp()}] You: {text}\n\n", "user")
    smooth_scroll_to_end()

def insert_bot(text: str):
    """Insert a bot message into the chat."""
    chat.insert(tk.END, f"🤖 [{timestamp()}] Assistant: {text}\n\n", "assistant")
    smooth_scroll_to_end()

# Typing animation state
typing_animation_id = None
typing_dots = 0

def animate_typing():
    """Animate the typing indicator with moving dots."""
    global typing_animation_id, typing_dots
    lines = chat.get("1.0", tk.END).splitlines()
    if lines and "Assistant is typing" in lines[-1]:
        typing_dots = (typing_dots + 1) % 4
        dots = "." * typing_dots
        chat.delete("end-2l", "end-1l")
        chat.insert(tk.END, f"🤖 Assistant is typing{dots}\n", "meta")
        chat.see(tk.END)
        typing_animation_id = root.after(500, animate_typing)

def show_typing() -> None:
    """Show typing indicator."""
    global typing_dots
    typing_dots = 0
    chat.insert(tk.END, "🤖 Assistant is typing\n", "meta")
    chat.see(tk.END)
    chat.update_idletasks()
    animate_typing()

def clear_typing() -> None:
    """Clear typing indicator."""
    global typing_animation_id
    if typing_animation_id:
        root.after_cancel(typing_animation_id)
        typing_animation_id = None
    lines = chat.get("1.0", tk.END).splitlines()
    if lines and "Assistant is typing" in lines[-1]:
        chat.delete("end-2l", "end-1l")

def do_send():
    """Send the user's message and get a response."""
    text = get_entry_text()
    if text == PLACEHOLDER:
        text = ""
    if not text:
        return
    set_entry_text("")
    set_placeholder()
    insert_user(text)

    entry.configure(state="disabled")
    send_btn.state(["disabled"])
    clear_btn.state(["disabled"])
    show_typing()

    def worker():
        reply = ask_llm(text)
        def finish():
            clear_typing()
            insert_bot(reply)
            # Auto-save after each message
            auto_save_current_conversation()
            refresh_conversation_list()
            entry.configure(state="normal")
            send_btn.state(["!disabled"])
            clear_btn.state(["!disabled"])
            entry.focus()
        root.after(0, finish)

    threading.Thread(target=worker, daemon=True).start()

def auto_save_current_conversation() -> None:
    """Auto-save the current conversation."""
    global current_conversation_id, current_conversation_title
    if not current_conversation_id:
        current_conversation_id = generate_conversation_id()
    if current_conversation_title == "New Chat":
        current_conversation_title = get_conversation_title(messages)
    save_conversation(current_conversation_id, current_conversation_title, messages)

def refresh_conversation_list() -> None:
    """Refresh the conversation list in the sidebar."""
    # Clear existing items
    for widget in conv_list_frame.winfo_children():
        widget.destroy()

    conversations = list_conversations()

    for conv_data in conversations:
        conv_id = conv_data.get("id")
        title = conv_data.get("title", "Untitled")
        timestamp_str = conv_data.get("timestamp", "")

        # Parse timestamp for display
        try:
            dt = datetime.fromisoformat(timestamp_str)
            time_str = dt.strftime("%b %d, %H:%M")
        except Exception:
            time_str = ""

        # Conversation item frame
        is_active = (conv_id == current_conversation_id)
        bg_color = COLORS["user_bubble"] if is_active else COLORS["panel"]

        conv_frame = tk.Frame(conv_list_frame, bg=bg_color, cursor="hand2",
                             highlightthickness=1, highlightbackground=COLORS["border"])
        conv_frame.pack(fill=tk.X, pady=2, padx=2)

        # Inner padding frame
        inner_conv = tk.Frame(conv_frame, bg=bg_color)
        inner_conv.pack(fill=tk.BOTH, padx=8, pady=6)

        # Title
        title_label = tk.Label(inner_conv, text=title, bg=bg_color, fg=COLORS["text"],
                              font=("SF Pro Text", 11), anchor="w", justify=tk.LEFT)
        title_label.pack(fill=tk.X)

        # Timestamp
        if time_str:
            time_label = tk.Label(inner_conv, text=time_str, bg=bg_color, fg=COLORS["muted"],
                                 font=("SF Pro Text", 9), anchor="w")
            time_label.pack(fill=tk.X)

        # Bind click to load conversation
        for widget in [conv_frame, inner_conv, title_label] + ([time_label] if time_str else []):
            widget.bind("<Button-1>", lambda _, cid=conv_id: load_conversation_to_chat(cid))

        # Right-click menu for delete
        def show_context_menu(event, cid=conv_id):
            menu = tk.Menu(root, tearoff=0, bg=COLORS["panel"], fg=COLORS["text"],
                          activebackground=COLORS["accent"], activeforeground=COLORS["text"])
            menu.add_command(label="Delete", command=lambda: delete_conversation_item(cid))
            menu.add_command(label="Rename", command=lambda: rename_conversation_item(cid))
            menu.post(event.x_root, event.y_root)

        conv_frame.bind("<Button-2>", lambda event, cid=conv_id: show_context_menu(event, cid))
        conv_frame.bind("<Button-3>", lambda event, cid=conv_id: show_context_menu(event, cid))

def load_conversation_to_chat(conv_id: str) -> None:
    """Load a saved conversation into the chat."""
    global messages, current_conversation_id, current_conversation_title

    conv_data = load_conversation(conv_id)
    if not conv_data:
        return

    # Clear current chat
    chat.delete("1.0", tk.END)

    # Load messages
    messages = conv_data.get("messages", [{"role": "system", "content": SYSTEM_PROMPT}])
    current_conversation_id = conv_id
    current_conversation_title = conv_data.get("title", "Untitled")

    # Display messages in chat
    for msg in messages:
        role = msg.get("role")
        content = msg.get("content", "")
        if role == "user":
            chat.insert(tk.END, f"🧑 You: {content}\n\n", "user")
        elif role == "assistant":
            chat.insert(tk.END, f"🤖 Assistant: {content}\n\n", "assistant")

    smooth_scroll_to_end()
    refresh_conversation_list()

def delete_conversation_item(conv_id: str) -> None:
    """Delete a conversation after confirmation."""
    global current_conversation_id

    if messagebox.askyesno("Delete Conversation", "Are you sure you want to delete this conversation?"):
        delete_conversation(conv_id)
        if conv_id == current_conversation_id:
            start_new_chat()
        else:
            refresh_conversation_list()

def rename_conversation_item(conv_id: str) -> None:
    """Rename a conversation."""
    conv_data = load_conversation(conv_id)
    if not conv_data:
        return

    new_title = simpledialog.askstring("Rename Conversation",
                                       "Enter new title:",
                                       initialvalue=conv_data.get("title", ""))
    if new_title and new_title.strip():
        conv_data["title"] = new_title.strip()
        save_conversation(conv_id, new_title.strip(), conv_data.get("messages", []))
        if conv_id == current_conversation_id:
            global current_conversation_title
            current_conversation_title = new_title.strip()
        refresh_conversation_list()

def start_new_chat() -> None:
    """Start a new chat conversation."""
    global messages, current_conversation_id, current_conversation_title

    chat.delete("1.0", tk.END)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    current_conversation_id = generate_conversation_id()
    current_conversation_title = "New Chat"

    insert_bot("Hello! How can I assist you today?")
    refresh_conversation_list()
    entry.focus_set()

def clear_chat() -> None:
    """Clear chat (starts a new conversation)."""
    start_new_chat()

def on_return(event):
    """Handle Return key - send message (Shift+Return for newline)."""
    if event.state & 0x1:  # Shift key is pressed
        return None  # Allow default newline behavior
    else:
        do_send()
        return "break"  # Prevent default newline

# Bind button commands
send_btn.configure(command=do_send)
clear_btn.configure(command=clear_chat)
new_chat_btn.configure(command=start_new_chat)
entry.bind("<Return>", on_return)
entry.bind("<KP_Enter>", on_return)

# Load settings from disk
load_settings()

# Initialize with a new conversation
current_conversation_id = generate_conversation_id()
current_conversation_title = "New Chat"

# Load conversation list
refresh_conversation_list()

# Display welcome message
insert_bot("Hello! How can I assist you today?")
entry.focus_set()

# Start the application
root.mainloop()
