import asyncio
import ctypes
import html
import os
import re
import sys
import requests
import threading
import time
import tkinter as tk
from tkinter import ttk
from datetime import datetime
from PIL import Image, ImageDraw
import pystray
from winsdk.windows.ui.notifications.management import UserNotificationListener, UserNotificationListenerAccessStatus
from winsdk.windows.ui.notifications import NotificationKinds

# ==========================================
# SINGLE INSTANCE CHECK (Named Mutex)
# ==========================================
MUTEX_NAME = "Global\\TelegramNotifier_SingleInstance_Mutex_v1"
kernel32 = ctypes.windll.kernel32
mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
    sys.exit(0)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")

running = True
is_paused = False
global_icon = None
is_online = True
sent_count = 0
last_hide_time = 0
root = None
log_text = None
title_label = None

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

def enable_dark_mode_menu():
    try:
        uxtheme = ctypes.windll.uxtheme
        uxtheme[135].argtypes = [ctypes.c_int]
        uxtheme[135](2)
        uxtheme[136]()
    except Exception:
        pass

def log(msg):
    print(msg)
    if root and log_text:
        root.after(0, lambda: _append_log(msg))

def _append_log(msg):
    try:
        clean_msg = html.unescape(msg)
        time_str = f"[{datetime.now().strftime('%I:%M:%S %p')}]\n"
        log_text.insert(tk.END, time_str, "timestamp")

        tokens = re.split(r'(</?[bi]>)', clean_msg)
        current_tags = []
        for token in tokens:
            if token == "<b>":
                current_tags.append("bold")
            elif token == "</b>":
                if "bold" in current_tags:
                    current_tags.remove("bold")
            elif token == "<i>":
                current_tags.append("italic")
            elif token == "</i>":
                if "italic" in current_tags:
                    current_tags.remove("italic")
            elif token:
                log_text.insert(tk.END, token, tuple(current_tags))

        log_text.insert(tk.END, "\n\n")
        log_text.see(tk.END)
    except Exception:
        pass

def create_bell_icon(state="normal"):
    image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    if state == "blink":
        bg_color = (0, 180, 235)
        bell_color = (255, 255, 255)
        clapper_color = (0, 136, 204)
    elif state == "inactive":
        bg_color = (35, 18, 20)
        bell_color = (255, 100, 100)
        clapper_color = (180, 40, 40)
    elif state == "paused":
        bg_color = (28, 35, 45)
        bell_color = (120, 170, 210)  # Frozen ice-blue
        clapper_color = (70, 100, 130)
    else:  # normal
        bg_color = (24, 25, 28)
        bell_color = (0, 180, 235)
        clapper_color = (255, 255, 255)
        
    draw.ellipse((2, 2, 62, 62), fill=bg_color)
    draw.ellipse((28, 12, 36, 20), fill=bell_color)
    draw.chord((20, 18, 44, 42), 180, 360, fill=bell_color)
    draw.polygon([(20, 30), (44, 30), (50, 42), (14, 42)], fill=bell_color)
    draw.rounded_rectangle((12, 41, 52, 45), radius=2, fill=bell_color)
    draw.ellipse((27, 44, 37, 51), fill=clapper_color)
        
    return image

icon_normal = create_bell_icon("normal")
icon_blink = create_bell_icon("blink")
icon_inactive = create_bell_icon("inactive")
icon_paused = create_bell_icon("paused")

def update_ui_state():
    global global_icon, is_paused, is_online, sent_count, title_label
    if global_icon is None:
        return

    if is_paused:
        global_icon.icon = icon_paused
        status_str = "Paused / Standby"
        if root and title_label:
            root.after(0, lambda: title_label.config(text="⏸ Notifications Paused (Standby)", fg="#ffb703"))
    elif not is_online:
        global_icon.icon = icon_inactive
        status_str = "Inactive - Offline"
        if root and title_label:
            root.after(0, lambda: title_label.config(text="🔴 Offline", fg="#ff4d4d"))
    else:
        global_icon.icon = icon_normal
        status_str = "Active"
        if root and title_label:
            root.after(0, lambda: title_label.config(text="● Live Console Log", fg="#00d2ff"))

    global_icon.title = f"Telegram Notifier ({status_str})\nNotifications Sent: {sent_count}"

def set_status(online: bool):
    global is_online
    if is_online != online:
        is_online = online
        update_ui_state()
        if online:
            log("🟢 Status: Reconnected / Active")
        else:
            log("🔴 Status: Offline / Inactive")

def toggle_pause(icon=None, item=None):
    global is_paused
    is_paused = not is_paused
    update_ui_state()
    if is_paused:
        log("⏸ Status: Notifications Paused (Standby)")
    else:
        log("▶ Status: Notifications Resumed (Active)")

def blink_animation():
    if global_icon is None or not is_online or is_paused:
        return
    try:
        for _ in range(4):
            global_icon.icon = icon_blink
            time.sleep(0.12)
            global_icon.icon = icon_normal if not is_paused else icon_paused
            time.sleep(0.12)
    except Exception:
        pass

def trigger_blink():
    threading.Thread(target=blink_animation, daemon=True).start()

def check_connection():
    try:
        requests.get("https://api.telegram.org", timeout=3)
        return True
    except Exception:
        return False

def hide_logs():
    global last_hide_time
    if root:
        root.withdraw()
        last_hide_time = time.time()

def toggle_logs_popup(icon=None, item=None):
    if not root:
        return

    def _toggle():
        global last_hide_time
        now = time.time()

        if root.winfo_viewable():
            hide_logs()
        elif now - last_hide_time > 0.35:
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))

            sw = root.winfo_screenwidth()
            sh = root.winfo_screenheight()
            w, h = 480, 280

            pos_x = pt.x - (w // 2)
            if pos_x + w > sw - 12:
                pos_x = sw - w - 12
            if pos_x < 12:
                pos_x = 12

            pos_y = pt.y - h - 15
            if pos_y < 12:
                pos_y = pt.y + 24

            root.geometry(f"{w}x{h}+{pos_x}+{pos_y}")
            root.deiconify()
            root.lift()
            root.focus_force()

    root.after(0, _toggle)

def stop_script(icon=None, item=None):
    global running
    running = False
    if global_icon:
        global_icon.stop()
    os._exit(0)

def send_telegram(text):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        r = requests.post(url, json={"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"}, timeout=5)
        return r.status_code == 200
    except Exception:
        return False

async def main():
    global running, sent_count
    listener = UserNotificationListener.current
    status = await listener.request_access_async()
    
    if status != UserNotificationListenerAccessStatus.ALLOWED:
        set_status(False)
        log("❌ ACCESS DENIED by Windows.")
        return

    log("✅ Actively listening for notifications...")
    
    try:
        existing = await listener.get_notifications_async(NotificationKinds.TOAST)
        last_id = max([n.id for n in existing], default=0)
    except Exception:
        last_id = 0

    while running:
        if is_paused:
            # Drain new notifications into last_id so they are ignored when unpaused
            try:
                notifs = await listener.get_notifications_async(NotificationKinds.TOAST)
                if notifs:
                    last_id = max([n.id for n in notifs], default=last_id)
            except Exception:
                pass
            await asyncio.sleep(2)
            continue

        network_ok = check_connection()
        set_status(network_ok)

        if network_ok:
            try:
                notifs = await listener.get_notifications_async(NotificationKinds.TOAST)
                for n in notifs:
                    if not running or is_paused:
                        break
                    if n.id > last_id:
                        last_id = n.id
                        
                        trigger_blink()
                        timestamp = datetime.now().strftime("%I:%M:%S %p - %d/%m/%Y")
                        
                        app_name = "Application"
                        try:
                            app_name = n.app_info.display_info.display_name
                        except Exception:
                            try:
                                app_name = n.app_info.id
                            except Exception:
                                pass

                        texts = []
                        try:
                            if hasattr(n.notification, "visual") and n.notification.visual:
                                for binding in n.notification.visual.bindings:
                                    for element in binding.get_text_elements():
                                        if element.text and element.text.strip():
                                            texts.append(element.text.strip())
                        except Exception as e:
                            log(f"Error reading text: {e}")

                        app_clean = html.escape(app_name)
                        texts_clean = [html.escape(t) for t in texts]
                        body = "\n".join(texts_clean) if texts_clean else "(No text)"
                        
                        msg = f"🔔 <b>{app_clean}</b> <i>({timestamp})</i>\n{body}"
                        
                        sent = send_telegram(msg)
                        if sent:
                            sent_count += 1
                            update_ui_state()
                            log(f"📩 Sent to Telegram:\n{msg}")
                        else:
                            log(f"❌ Failed to send:\n{msg}")
                            set_status(False)
            except Exception as e:
                log(f"Loop error: {e}")
                set_status(False)
                
        await asyncio.sleep(3)

def start_asyncio_thread(loop):
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(main())
    except Exception:
        pass

def setup_gui():
    global root, log_text, title_label
    root = tk.Tk()
    
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", 0.92)
    root.configure(bg="#2b2d31", highlightbackground="#3f4147", highlightthickness=1)
    
    def _on_focus_out(event):
        root.after(150, _verify_focus_loss)

    def _verify_focus_loss():
        if root and root.winfo_viewable():
            fg_hwnd = ctypes.windll.user32.GetForegroundWindow()
            my_hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
            if my_hwnd == 0:
                my_hwnd = root.winfo_id()
            if fg_hwnd != my_hwnd and fg_hwnd != root.winfo_id():
                hide_logs()

    root.bind("<FocusOut>", _on_focus_out)
    root.withdraw()

    frame = tk.Frame(root, bg="#1e1f22", bd=0)
    frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    title_label = tk.Label(
        frame, 
        text="● Live Console Log", 
        font=("Segoe UI", 9, "bold"), 
        bg="#1e1f22", 
        fg="#00d2ff", 
        anchor="w"
    )
    title_label.pack(fill=tk.X, padx=5, pady=(4, 4))

    text_container = tk.Frame(frame, bg="#111214")
    text_container.pack(fill=tk.BOTH, expand=True)

    style = ttk.Style()
    style.theme_use('clam')
    style.configure(
        "Dark.Vertical.TScrollbar",
        troughcolor="#111214",
        background="#3f4147",
        bordercolor="#1e1f22",
        arrowcolor="#00d2ff",
        relief="flat"
    )
    style.map("Dark.Vertical.TScrollbar", background=[('active', '#50535a')])

    scrollbar = ttk.Scrollbar(text_container, orient="vertical", style="Dark.Vertical.TScrollbar")
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    log_text = tk.Text(
        text_container,
        wrap=tk.WORD,
        bg="#111214",
        fg="#23a55a",
        selectbackground="#005f87",
        selectforeground="#ffffff",
        font=("Consolas", 9),
        bd=0,
        highlightthickness=0,
        padx=8,
        pady=8,
        yscrollcommand=scrollbar.set
    )
    log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=log_text.yview)

    log_text.tag_configure("timestamp", foreground="#7289da", font=("Consolas", 8))
    log_text.tag_configure("bold", font=("Segoe UI", 9, "bold"), foreground="#ffffff")
    log_text.tag_configure("italic", font=("Segoe UI", 8, "italic"), foreground="#949ba4")

    def _block_typing(event):
        if (event.state & 12) and event.keysym.lower() in ('c', 'a'):
            return None
        if event.keysym in ('Up', 'Down', 'Left', 'Right', 'Prior', 'Next', 'Home', 'End'):
            return None
        return "break"

    def _select_all(event):
        log_text.tag_add(tk.SEL, "1.0", tk.END)
        log_text.mark_set(tk.INSERT, "1.0")
        log_text.see(tk.INSERT)
        return "break"

    log_text.bind("<Key>", _block_typing)
    log_text.bind("<Control-a>", _select_all)
    log_text.bind("<Control-A>", _select_all)

if __name__ == "__main__":
    enable_dark_mode_menu()

    setup_gui()

    loop = asyncio.new_event_loop()
    async_thread = threading.Thread(target=start_asyncio_thread, args=(loop,), daemon=True)
    async_thread.start()

    menu = pystray.Menu(
        pystray.MenuItem('Toggle Live Logs', toggle_logs_popup, default=True),
        pystray.MenuItem(lambda text: "▶ Resume Notifier" if is_paused else "⏸ Pause Notifier", toggle_pause),
        pystray.MenuItem('Quit TelegramNotifier', stop_script)
    )
    global_icon = pystray.Icon("TelegramNotifier", icon_normal, "Telegram Notifier (Active)\nNotifications Sent: 0", menu)
    
    tray_thread = threading.Thread(target=global_icon.run, daemon=True)
    tray_thread.start()

    root.mainloop()
    
    running = False
    os._exit(0)