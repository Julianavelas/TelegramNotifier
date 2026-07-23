# TelegramNotifier 🔔

A lightweight, silent Windows background utility that forwards native Windows 10/11 desktop notifications to a Telegram chat in real-time.

## Features

- 🔕 **Silent & Native**: Runs in the background with Windows system tray support and single-instance process locking (`Mutex`).
- 📋 **Live Log Flyout**: Windows 11-styled dark glass flyout window pinned above the taskbar with smooth focus-loss autohide.
- 🔔 **Custom Tray States**: Dynamic tray icon with real-time state indicators (Active, Blinking on receipt, Offline, and Paused).
- ⏸ **Pause / Standby**: Pause notification relay directly from the system tray menu without stopping the process.
- 💬 **Formatted Messages**: Renders bold (`<b>`) and italic (`<i>`) text tags with automatic HTML unescaping.

## Setup & Installation

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/Julianavelas/TelegramNotifier.git](https://github.com/Julianavelas/TelegramNotifier.git)
   cd TelegramNotifier
   ```

2. **Install required packages:**
   ```bash
   pip install winsdk pystray pillow requests
   ```

3. **Configure your credentials:**
   Open `notify_telegram.pyw` and set your Bot Token and Chat ID:
   ```python
   BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
   CHAT_ID = "YOUR_CHAT_ID_HERE"
   ```

4. **Run the script:**
   ```bash
   pythonw notify_telegram.pyw
   ```

## Compiling to Portable `.exe`

Generate the application icon and build the standalone executable with PyInstaller:

```bash
# 1. Generate icon
python generate_icon.py

# 2. Build executable
pyinstaller --noconsole --onefile --clean --icon="bell_icon.ico" --name="TelegramNotifier" notify_telegram.pyw
```

The compiled `TelegramNotifier.exe` will be generated inside the `dist/` directory.