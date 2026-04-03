import requests
import json
import time
import sys
import threading
import random
import os
from urllib.parse import urlparse, parse_qs

# ========================
# CONFIG
# ========================
BASE_URL = "https://www.clubhouseapi.com/api/"
JOIN_CHANNEL_URL = BASE_URL + "join_channel"
ACTIVE_PING_URL = BASE_URL + "active_ping"
LEAVE_CHANNEL_URL = BASE_URL + "leave_channel"
AUDIENCE_URL = BASE_URL + "audience_reply"
ACCEPT_SPEAKER_URL = BASE_URL + "become_speaker"

# === COLORS ===
RED = "\033[91m"; GREEN = "\033[92m"; YELLOW = "\033[93m"; CYAN = "\033[96m"; RESET = "\033[0m"

# === GLOBALS ===
bot_status = {}            # {token_prefix: {"status": str, "channel": str}}
auto_status_refresh = threading.Event()
tokens = []
channel_id = None
MODE = "join"
start_time = time.time()

# ========================
# UI HELPERS
# ========================
def clear_console():
    os.system("cls" if os.name == "nt" else "clear")

def print_header():
    print(f"{CYAN}=================================================>")
    print(f"{YELLOW}        CLUBHOUSE MULTI-BOT DASHBOARD")
    print(f"{GREEN}        Developed by Kaashinadh")
    print(f"{CYAN}=================================================>{RESET}\n")

def get_runtime():
    elapsed = int(time.time() - start_time)
    h, m, s = elapsed // 3600, (elapsed % 3600) // 60, elapsed % 60
    return f"{h:02}:{m:02}:{s:02}"

def list_bot_status():
    clear_console()
    print_header()

    total = len(bot_status)
    joined = sum(1 for b in bot_status.values() if b["status"] == "Joined")
    left = sum(1 for b in bot_status.values() if b["status"] == "Left")
    failed = sum(1 for b in bot_status.values() if b["status"] == "Failed")
    online = joined

    print(f"{CYAN}📊 BOT STATUS OVERVIEW{RESET}")
    print(
        f"{GREEN}Total: {total:<5}{RESET} | "
        f"{GREEN}Joined: {joined:<5}{RESET} | "
        f"{RED}Left: {left:<5}{RESET} | "
        f"{YELLOW}Failed: {failed:<5}{RESET} | "
        f"{CYAN}Online: {online:<5}{RESET} | "
        f"{YELLOW}⏱ Runtime: {get_runtime()}{RESET}\n"
    )

    print(f"{CYAN}{'BOT':<10}{'STATUS':<15}{'CHANNEL':<20}{'LAST UPDATE':<20}{RESET}")
    print(f"{CYAN}{'-'*80}{RESET}")

    now = time.strftime("%H:%M:%S")
    if total == 0:
        print(f"{YELLOW}⚠️ No bots started yet.{RESET}")
    else:
        for token_prefix, info in bot_status.items():
            color = GREEN if info["status"] == "Joined" else (RED if info["status"] == "Left" else YELLOW)
            print(f"{color}{token_prefix:<10}{info['status']:<15}{info['channel']:<20}{now:<20}{RESET}")

    print(f"\n{CYAN}Commands:{RESET} /h /u /a /3 /list /autolist /stoplist /exit\n")

# ========================
# TOKEN & CHANNEL HELPERS
# ========================
def load_tokens(filename="tokens1.txt"):
    try:
        with open(filename, "r") as f:
            data = [line.strip() for line in f if line.strip()]
        print(f"{GREEN}🔑 Loaded {len(data)} tokens{RESET}")
        return data
    except FileNotFoundError:
        print(f"{RED}❌ {filename} not found{RESET}")
        sys.exit(1)

def extract_channel_from_link(room_link):
    try:
        room_link = room_link.strip()
        if "/" not in room_link and "?" not in room_link:
            return room_link
        parsed = urlparse(room_link)
        if "/room/" in parsed.path:
            ch = parsed.path.split("/room/")[1]
            return ch.split("?")[0].strip()
        if parsed.scheme == "clubhouse":
            q = parse_qs(parsed.query)
            if "channel" in q:
                return q["channel"][0].strip()
        print(f"{RED}❌ Invalid room link{RESET}")
        return None
    except Exception as e:
        print(f"{RED}❌ Link error: {e}{RESET}")
        return None

# ========================
# CLUBHOUSE ACTIONS
# ========================
def raise_hand(token, channel):
    try:
        headers = {"Authorization": f"Token {token}"}
        payload = {"channel": channel, "raise_hands": True}
        r = requests.post(AUDIENCE_URL, headers=headers, json=payload)
        if r.status_code == 200:
            print(f"✋ {token[:6]} raised hand in {channel}")
        else:
            print(f"❌ {token[:6]} failed raise hand: {r.text}")
    except Exception as e:
        print(f"{RED}⚠️ Error raising hand: {e}{RESET}")

def unraise_hand(token, channel):
    try:
        headers = {"Authorization": f"Token {token}"}
        payload = {"channel": channel, "raise_hands": False}
        r = requests.post(AUDIENCE_URL, headers=headers, json=payload)
        if r.status_code == 200:
            print(f"🙅 {token[:6]} unraised hand in {channel}")
        else:
            print(f"❌ {token[:6]} failed unraise: {r.text}")
    except Exception as e:
        print(f"{RED}⚠️ Error unraising: {e}{RESET}")

def accept_speaker(token, channel):
    try:
        headers = {"Authorization": f"Token {token}"}
        payload = {"channel": channel}
        r = requests.post(ACCEPT_SPEAKER_URL, headers=headers, json=payload)
        if r.status_code == 200:
            print(f"🎤 {token[:6]} accepted speaker invite in {channel}")
        else:
            print(f"❌ {token[:6]} failed accept speaker: {r.text}")
    except Exception as e:
        print(f"{RED}⚠️ Accept error: {e}{RESET}")

# ========================
# BOT LOGIC
# ========================
def run_bot(token, channel_id, mode, auto_leave_minutes=None):
    headers = {"Authorization": f"Token {token}", "Content-Type": "application/json"}

    def join_channel():
        payload = {"channel": channel_id}
        try:
            r = requests.post(JOIN_CHANNEL_URL, headers=headers, json=payload)
            if r.status_code == 200:
                bot_status[token[:6]] = {"status": "Joined", "channel": channel_id}
                print(f"[{token[:6]}...] ✅ Joined channel")
                return True
            else:
                bot_status[token[:6]] = {"status": "Failed", "channel": channel_id}
                print(f"[{token[:6]}...] ⚠️ Join failed ({r.status_code})")
                return False
        except Exception as e:
            print(f"[{token[:6]}...] ⚠️ Error joining: {e}")
            return False

    def leave_channel():
        payload = {"channel": channel_id}
        try:
            r = requests.post(LEAVE_CHANNEL_URL, headers=headers, json=payload)
            bot_status[token[:6]] = {"status": "Left", "channel": channel_id}
            if r.status_code == 200:
                print(f"[{token[:6]}...] 👋 Left channel")
            else:
                print(f"[{token[:6]}...] ⚠️ Leave failed ({r.status_code})")
        except Exception as e:
            print(f"[{token[:6]}...] ⚠️ Leave error: {e}")

    def ping_loop(stop_event):
        while not stop_event.is_set():
            try:
                requests.post(ACTIVE_PING_URL, headers=headers, json={"channel": channel_id})
            except:
                pass
            time.sleep(15)

    if join_channel():
        if not auto_status_refresh.is_set():
            threading.Thread(target=auto_status_updater, daemon=True).start()

        stop_event = threading.Event()
        threading.Thread(target=ping_loop, args=(stop_event,), daemon=True).start()

        if mode == "auto":
            print(f"[{token[:6]}...] ⏳ Auto-leave in {auto_leave_minutes} min")
            time.sleep(auto_leave_minutes * 60)
            stop_event.set()
            leave_channel()
        elif mode == "join":
            while True:
                time.sleep(1)
        elif mode == "leave":
            leave_channel()

# ========================
# AUTO STATUS REFRESH
# ========================
def auto_status_updater():
    while not auto_status_refresh.is_set():
        list_bot_status()
        time.sleep(30)

# ========================
# COMMAND LISTENER
# ========================
def command_listener():
    while True:
        cmd = input(f"{YELLOW}>> {RESET}").strip().lower()
        if cmd == "/h":
            for t in tokens: raise_hand(t, channel_id)
        elif cmd == "/u":
            for t in tokens: unraise_hand(t, channel_id)
        elif cmd == "/a":
            for t in tokens: accept_speaker(t, channel_id)
        elif cmd == "/3":
            print(f"{YELLOW}Switching to join + auto-leave mode...{RESET}")
            auto_leave_mode()
        elif cmd == "/list":
            list_bot_status()
        elif cmd == "/autolist":
            threading.Thread(target=auto_status_updater, daemon=True).start()
            print(f"{CYAN}🔁 Auto-refresh started (30 s){RESET}")
        elif cmd == "/stoplist":
            auto_status_refresh.set()
            print(f"{RED}🛑 Auto-refresh stopped{RESET}")
        elif cmd == "/exit":
            auto_status_refresh.set()
            clear_console()
            print(f"{RED}👋 Exiting dashboard...{RESET}")
            sys.exit(0)
        else:
            print(f"{RED}Unknown command: {cmd}{RESET}")

# ========================
# JOIN+AUTO-LEAVE
# ========================
def auto_leave_mode():
    try:
        mins = float(input("Enter auto-leave time in minutes: "))
    except:
        print(f"{YELLOW}Invalid, using 1 min{RESET}")
        mins = 1.0
    for i, t in enumerate(tokens, 1):
        threading.Thread(target=run_bot, args=(t, channel_id, "auto", mins), daemon=True).start()
        if i < len(tokens): time.sleep(5)
    print(f"{GREEN}✅ All bots running with auto-leave!{RESET}")

# ========================
# MAIN
# ========================
if __name__ == "__main__":
    clear_console()
    print_header()

    print("Select option:")
    print("1 – Join channel")
    print("2 – Leave channel")
    print("3 – Join + Auto-leave")
    choice = input("Enter choice: ").strip()

    MODE = "join" if choice == "1" else "leave" if choice == "2" else "auto"

    channel_input = input("Enter channel link or ID: ").strip()
    channel_id = extract_channel_from_link(channel_input)
    if not channel_id: sys.exit(1)

    tokens = load_tokens("tokens1.txt")

    try:
        num = int(input(f"Enter number of tokens to use (max {len(tokens)}): "))
        if num <= 0 or num > len(tokens): num = len(tokens)
    except: num = len(tokens)

    tokens = tokens[:num]

    try:
        delay = float(input("Enter delay between tokens (sec): "))
    except: delay = 5.0

    for i, t in enumerate(tokens, 1):
        print(f"{YELLOW}[{i}/{len(tokens)}] Starting bot...{RESET}")
        threading.Thread(
            target=run_bot,
            args=(t, channel_id, MODE, 1 if MODE == "auto" else None),
            daemon=True
        ).start()
        if i < len(tokens): time.sleep(delay)

    threading.Thread(target=command_listener, daemon=True).start()
    while True:
        time.sleep(1)
