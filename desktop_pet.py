import tkinter as tk
import math
import random
import json
import os
import sys
import re
import hashlib
import threading
import time
import subprocess
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4
from PIL import Image, ImageTk, ImageOps, ImageFilter, ImageDraw


# ===== 基本設定 =====
APP_NAME = "KaBee 桌面寵物"
APP_VERSION = "1.1.0"
UPDATE_USER_AGENT = "KaBeeDesktopPet"
VERSION_FORMAT = re.compile(r"v?([0-9]{1,9}(?:\.[0-9]{1,9}){0,3})")
BASE_DIR = Path(__file__).resolve().parent


def resource_path(filename):
    """取得開發模式或 PyInstaller one-file 模式中的內嵌素材路徑。"""
    bundle_dir = Path(getattr(sys, "_MEIPASS", BASE_DIR))
    return bundle_dir / filename


# EXE 版本將使用者設定放在 LocalAppData，避免寫入受保護的安裝目錄。
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    _local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    DATA_DIR = _local_app_data / "KaBeeDesktopPet"
else:
    APP_DIR = BASE_DIR
    DATA_DIR = APP_DIR
DATA_DIR.mkdir(parents=True, exist_ok=True)

WALK_GIF_PATH = resource_path("pet_walk.gif")
STANDBY_BUTTERFLY_GIF_PATH = resource_path("KaBee_待機_01_小蝴蝶飛過_眼睛追視_透明(1).gif")
STANDBY_IDLE_GIF_PATH = resource_path("KaBee_BEE69F_02_B7E5B3BCE69B9CE7BC_80E68E.gif")
SAD_STANDBY_GIF_PATH = resource_path("KaBee_低落限定待機.gif")
HUNGRY_STANDBY_GIF_PATH = resource_path("KaBee_hungry.gif")
ICON_PATH = resource_path("KaBee.ico")
ICON_PNG_PATH = resource_path("KaBee_icon.png")
VERSION_PATH = resource_path("version.txt")
BUNDLED_UPDATE_CONFIG = resource_path("update_config.json")
WINDOWS_UPDATE_SCRIPT = resource_path("apply_windows_update.ps1")
UPDATE_CONFIG_PATH = APP_DIR / "update_config.json"
SETTINGS_PATH = DATA_DIR / "pet_settings.json"
SAVE_PATH = DATA_DIR / "kabee_save.json"

# ===== 親密度／陪伴／成就 =====
PETTING_REWARD = 15
PETTING_REWARD_CHANCE = 0.15
PETTING_REWARD_MAX_PER_HOUR = 4
PETTING_REWARD_COOLDOWN_SECONDS = 3
FEED_INTIMACY_GAIN = 10
LEVEL_BASE_REQUIREMENT = 100
LEVEL_REQUIREMENT_STEP = 20
ACHIEVEMENTS = {
    "bond_100": {"title": "永恆羈絆", "description": "親密度首次達到 Lv.100", "level": 100},
    "bond_1000": {"title": "永不分離・永恆的愛", "description": "親密度首次達到 Lv.1000", "level": 1000},
    "companionship_7": {"title": "七日相伴", "description": "陪伴卡be滿 7 天", "days": 7},
    "companionship_30": {"title": "月月相伴", "description": "陪伴卡be滿 30 天", "days": 30},
    "companionship_100": {"title": "百日相守", "description": "陪伴卡be滿 100 天", "days": 100},
    "companionship_365": {"title": "一年相伴", "description": "陪伴卡be滿 365 天", "days": 365},
    "companionship_1000": {"title": "千日相伴", "description": "陪伴卡be滿 1000 天", "days": 1000},
}

try:
    if VERSION_PATH.is_file():
        APP_VERSION = VERSION_PATH.read_text(encoding="utf-8-sig").strip() or APP_VERSION
except OSError:
    pass


DEFAULT_SCALE = 22          # 預設大小：22%
MIN_SCALE = 10              # 最小大小：10%
MAX_SCALE = 60              # 最大大小：60%
WALK_SPEED = 2.0            # 每一影格移動的像素
FRAME_MS = 40               # 動畫更新速度，40 約為每秒 25 張
ALPHA_THRESHOLD = 120       # 過濾太淡的半透明雜點，減少紫紅色破圖
TRANSPARENT_COLOR = "#ff00ff"
TRANSPARENT_RGB = (255, 0, 255)

# ===== 餵食動畫設定 =====
FOOD_GIF_PATHS = {
    "cookie": resource_path("pet_eat_cookie.gif"),
    "milk": resource_path("pet_drink_milk.gif"),
    "strawberry": resource_path("pet_eat_strawberry.gif"),
}
FOOD_FULLNESS_GAIN = {
    "cookie": 10,
    "milk": 25,
    "strawberry": 10,
}
DEFAULT_FULLNESS = 50
DEFAULT_MOOD = 50
# 離線狀態衰減：每離線 1 小時，飽食度 -2、心情 -1。
OFFLINE_FULLNESS_LOSS_PER_HOUR = 2.0
OFFLINE_MOOD_LOSS_PER_HOUR = 1.0
FOOD_MOOD_GAIN = {
    "cookie": 8,
    "milk": 6,
    "strawberry": 5,
}


# ===== 睡眠系統設定 =====
SLEEP_GIF_PATHS = {
    "light": resource_path("KaBee_睡覺_01_打瞌睡點頭_透明(1).gif"),
    "sleep": resource_path("熟睡動畫(2).gif"),
    "deep": resource_path("KaBee_睡覺_03_做美夢星星漂浮_透明(1).gif"),
}
SLEEP_STAGE_DURATION_MS = {
    "light": 30_000,  # 淺眠 30 秒
    "sleep": 30_000,  # 入眠 30 秒
}
AUTO_SLEEP_CHECK_MIN_MS = 60_000       # 每 1～3 分鐘隨機判斷一次
AUTO_SLEEP_CHECK_MAX_MS = 180_000
AUTO_SLEEP_CHANCE = 0.20               # 隨機待機事件中，20% 機率進入睡眠
BUTTERFLY_EVENT_CHANCE = 0.30           # 30% 機率觸發蝴蝶特殊待機
NORMAL_IDLE_EVENT_CHANCE = 0.50         # 50% 普通待機
LOW_MOOD_THRESHOLD = 20                # 心情必須低於 20 才進入傷心限定待機
HUNGER_STANDBY_THRESHOLD = 20           # 飢餓／飽食度 <= 20 時固定播放飢餓專屬待機 GIF
SAD_STANDBY_DURATION_MS = 8_000        # 傷心限定姿態停留約 8 秒
BUTTERFLY_DURATION_MS = 8_000          # 蝴蝶事件約 8 秒
DEEP_SLEEP_MIN_MS = 120_000             # 深眠隨機 2～5 分鐘後醒來
DEEP_SLEEP_MAX_MS = 300_000
SLEEP_WAKE_COOLDOWN_MS = 300_000        # 自動醒來後 5 分鐘內不再次自動入睡

# ===== 粉筆手繪風介面配色 =====
UI = {
    "window": "#F2F7F5",       # 淡薄荷紙色
    "paper": "#FFFEFA",        # 奶油白
    "card": "#FFFFFF",
    "ink": "#283546",          # 深藍墨色
    "muted": "#71808C",
    "cyan": "#72CDE8",          # 粉筆藍
    "cyan_light": "#E3F6FA",
    "yellow": "#F6D76B",
    "yellow_light": "#FFF7D9",
    "pink": "#F29AB5",
    "pink_light": "#FFF0F4",
    "line": "#D8E8E9",
    "track": "#E7EFF0",
    "green": "#8CCDB4",
}
# ====================


def load_saved_scale():
    """讀取上次使用的大小；第一次執行時使用預設 22%。"""
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        value = int(data.get("scale", DEFAULT_SCALE))
        return max(MIN_SCALE, min(MAX_SCALE, value))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return DEFAULT_SCALE


def save_scale(value):
    """將目前大小保存到 pet_settings.json，下次開啟仍會沿用。"""
    try:
        SETTINGS_PATH.write_text(
            json.dumps({"scale": int(value)}, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
    except OSError:
        # 即使無法儲存設定，仍不影響當次調整大小
        pass


def rgba_to_chromakey(image):
    """轉成 RGB 色鍵圖片，避免 Windows 將半透明邊緣顯示成紫紅色。"""
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    mask = alpha.point(lambda value: 255 if value >= ALPHA_THRESHOLD else 0)

    result = Image.new("RGB", rgba.size, TRANSPARENT_RGB)
    result.paste(rgba.convert("RGB"), mask=mask)
    return result


def load_gif_frames(path, description="動畫"):
    """讀取 GIF 的完整影格，保留透明背景及每格播放時間。"""
    if not path.is_file():
        raise FileNotFoundError(
            f"找不到{description}：{path}\n"
            f"請確認 {path.name} 和 desktop_pet.py 放在同一個資料夾。"
        )

    frames = []
    durations = []
    with Image.open(path) as gif:
        if getattr(gif, "n_frames", 1) < 1:
            raise ValueError(f"{description}沒有可播放的影格：{path.name}")
        for frame_index in range(gif.n_frames):
            gif.seek(frame_index)
            frames.append(gif.convert("RGBA").copy())
            durations.append(max(40, int(gif.info.get("duration", 100))))

    if not frames:
        raise ValueError(f"{description}沒有可播放的影格：{path.name}")
    return frames, durations


def make_pet_layers(path):
    """以 GIF 第一格作為待機時的外觀底圖，分離身體與黃色棒子。"""
    if not path.is_file():
        # ZIP 測試包可能未包含走路素材：以睡眠 GIF 的首格作為靜態備援，讓程式仍可啟動。
        fallback_candidates = [
            BASE_DIR / "KaBee_睡覺_01_打瞌睡點頭_透明(1).gif",
            BASE_DIR / "熟睡動畫(2).gif",
            BASE_DIR / "KaBee_睡覺_03_做美夢星星漂浮_透明(1).gif",
        ]
        fallback = next((candidate for candidate in fallback_candidates if candidate.is_file()), None)
        if fallback is None:
            raise FileNotFoundError(
                f"找不到走路動畫：{path.name}，且沒有可用的備援 GIF。\n"
                "請將 pet_walk.gif 放回程式資料夾。"
            )
        with Image.open(fallback) as source:
            source.seek(0)
            original = source.convert("RGBA").copy()
        # 無走路動畫時，不分離棒子，避免備援圖被誤處理。
        transparent = Image.new("RGBA", original.size, (0, 0, 0, 0))
        return original, transparent, (0, 0, 0, 1), original.size

    with Image.open(path) as source:
        source.seek(0)
        original = source.convert("RGBA").copy()

    # 利用 HSV 色彩條件找出黃色棒子
    hsv = original.convert("HSV")
    h, s, v = hsv.split()
    yellow = Image.new("L", original.size, 0)
    hp, sp, vp = h.load(), s.load(), v.load()
    yp = yellow.load()

    for y in range(original.height):
        for x in range(original.width):
            hue, sat, val = hp[x, y], sp[x, y], vp[x, y]
            # 放寬黃色辨識範圍，涵蓋棒子邊緣的抗鋸齒與暗黃色像素。
            if 12 <= hue <= 50 and sat >= 65 and val >= 75:
                yp[x, y] = 255

    # 擴張遮罩，將原圖中棒子周圍的邊緣像素一併移除，避免留下靜止棒子的底影。
    # 使用硬式遮罩，不做模糊，避免旋轉時形成半透明殘影。
    yellow = yellow.filter(ImageFilter.MaxFilter(5))
    original_alpha = original.getchannel("A")
    yellow = Image.frombytes(
        "L",
        yellow.size,
        bytes(255 if a and b else 0 for a, b in zip(yellow.tobytes(), original_alpha.tobytes()))
    )

    stick = original.copy()
    stick.putalpha(yellow)
    bbox = stick.getbbox()

    if bbox:
        stick = stick.crop(bbox)
    else:
        # 若沒有辨識到黃色，保留原圖，不做棒子揮動
        stick = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
        bbox = (original.width - 1, 0, original.width, 1)

    body = original.copy()
    body_alpha = body.getchannel("A")
    inverse_yellow = Image.eval(yellow, lambda p: 255 - p)
    body_alpha = Image.frombytes(
        "L",
        body.size,
        bytes(min(a, b) for a, b in zip(body_alpha.tobytes(), inverse_yellow.tobytes()))
    )
    body.putalpha(body_alpha)

    return body, stick, bbox, original.size



def version_key(version):
    """將 1.2.3 / v1.2.3 轉成可比較的整數版本序列。"""
    match = VERSION_FORMAT.fullmatch(str(version).strip())
    if not match:
        raise ValueError(f"無效的版本號：{version}")
    numbers = [int(part) for part in match[1].split(".")]
    return tuple(numbers + [0] * (4 - len(numbers)))


def is_newer_version(current, latest):
    """判斷遠端版本是否比目前版本新。"""
    return version_key(latest) > version_key(current)


def is_https_url(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and bool(parts.hostname) and parts.username is None


class HTTPSUpdateRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_https_url(newurl):
            raise ValueError("更新網址重新導向到不安全的網址。")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_update_url(request, timeout):
    opener = urllib.request.build_opener(HTTPSUpdateRedirectHandler())
    return opener.open(request, timeout=timeout)


def validate_update_manifest(data):
    """檢查更新資訊格式與下載安全性；更新檔必須使用 HTTPS 並提供 SHA-256。"""
    if not isinstance(data, dict):
        raise ValueError("更新資訊格式錯誤。")
    version = str(data.get("version", "")).strip()
    url = str(data.get("download_url", "")).strip()
    sha256 = str(data.get("sha256", "")).strip().lower()
    notes = str(data.get("release_notes", "")).strip()
    version_key(version)
    if not is_https_url(url) or not urlsplit(url).path.lower().endswith(".exe"):
        raise ValueError("更新下載網址必須是 HTTPS 的 Windows EXE 連結。")
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("更新資訊缺少有效的 SHA-256，為了安全已停止下載。")
    return {"version": version, "download_url": url, "sha256": sha256, "release_notes": notes}


def load_update_manifest(manifest_url, timeout=10):
    """從 HTTPS 更新網址讀取並驗證 JSON 更新資訊。"""
    if not is_https_url(manifest_url):
        raise ValueError("尚未設定有效的 HTTPS 更新來源。")
    request = urllib.request.Request(
        manifest_url,
        headers={"User-Agent": UPDATE_USER_AGENT, "Accept": "application/json"}
    )
    with open_update_url(request, timeout) as response:
        if not is_https_url(response.geturl()):
            raise ValueError("更新資訊重新導向到不安全的網址，已停止檢查。")
        raw = response.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("更新資訊檔案過大。")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("無法讀取更新資訊 JSON。") from error
    return validate_update_manifest(data)


def download_verified_update(url, expected_sha256, destination, timeout=30):
    """下載 EXE 並驗證 SHA-256，驗證成功後才交給更新程序。"""
    if not is_https_url(url):
        raise ValueError("更新檔下載網址必須使用 HTTPS。")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    digest = hashlib.sha256()
    total = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": UPDATE_USER_AGENT})
        with open_update_url(request, timeout) as response, temporary.open("wb") as output:
            if not is_https_url(response.geturl()):
                raise ValueError("更新檔重新導向到不安全的網址，已停止下載。")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > 300 * 1024 * 1024:
                    raise ValueError("更新檔超過 300 MB，已停止下載。")
                digest.update(chunk)
                output.write(chunk)
        if total == 0:
            raise ValueError("下載到的更新檔是空的。")
        if digest.hexdigest().lower() != expected_sha256.lower():
            raise ValueError("更新檔 SHA-256 驗證失敗，檔案可能不完整或已遭修改。")
        temporary.replace(destination)
        return destination
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def draw_rounded_rect(canvas, x1, y1, x2, y2, radius=16, fill="#FFFFFF", outline=None, width=1):
    """在 Canvas 上繪製圓角矩形，避免使用生硬的預設方框。"""
    radius = max(2, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2 - radius,
        x1, y1 + radius,
    ]
    return canvas.create_polygon(
        points, smooth=True, splinesteps=18,
        fill=fill, outline=outline or fill, width=width
    )


class RoundedPanel(tk.Canvas):
    """帶有圓角背景的容器，內容仍可使用一般 Tkinter 元件。"""
    def __init__(self, parent, width, height, fill=None, outline=None, radius=18, padding=10):
        self.panel_fill = fill or UI["card"]
        super().__init__(
            parent, width=width, height=height,
            bg=parent.cget("bg"), highlightthickness=0, bd=0
        )
        draw_rounded_rect(
            self, 1, 1, width - 1, height - 1,
            radius=radius, fill=self.panel_fill,
            outline=outline or UI["line"], width=1
        )
        self.content = tk.Frame(self, bg=self.panel_fill, bd=0, highlightthickness=0)
        self.create_window(
            padding, padding, anchor="nw", window=self.content,
            width=max(1, width - 2 * padding),
            height=max(1, height - 2 * padding)
        )


class ChalkProgress(tk.Frame):
    """粉筆色系進度條，供飽食度和心情使用。"""
    def __init__(self, parent, title, color, value=0, width=290):
        super().__init__(parent, bg=parent.cget("bg"), bd=0, highlightthickness=0)
        self.color = color
        self.value = max(0, min(100, int(value)))
        self.value_text = tk.Label(
            self, text=f"{title}  {self.value}%",
            bg=self.cget("bg"), fg=UI["ink"],
            font=("Microsoft JhengHei", 9, "bold"), anchor="w"
        )
        self.value_text.pack(fill="x", pady=(0, 3))
        self.canvas = tk.Canvas(
            self, width=width, height=15, bg=self.cget("bg"),
            bd=0, highlightthickness=0
        )
        self.canvas.pack(fill="x")
        self.title = title
        self.canvas.bind("<Configure>", lambda _event: self._draw())
        self._draw()

    def set_value(self, value):
        self.value = max(0, min(100, int(value)))
        self.value_text.configure(text=f"{self.title}  {self.value}%")
        self._draw()

    def _draw(self):
        self.canvas.delete("all")
        width = max(20, self.canvas.winfo_width())
        height = 15
        radius = height / 2
        draw_rounded_rect(
            self.canvas, 0, 1, width, height - 1,
            radius=radius, fill=UI["track"], outline=UI["track"], width=1
        )
        fill_width = max(height, (width - 2) * self.value / 100) if self.value > 0 else 0
        fill_width = min(width - 1, fill_width)
        if fill_width > 0:
            draw_rounded_rect(
                self.canvas, 1, 1, fill_width, height - 1,
                radius=min(radius, fill_width / 2),
                fill=self.color, outline=self.color, width=1
            )


def load_persistent_data():
    """讀取永久資料，並依上次保存時間計算離線期間飽食度與心情衰減。"""
    default = {"pet_name": "", "companionship_start": "", "intimacy": 0,
               "achievements": {}, "petting_reward_times": [], "last_petting_reward": 0,
               "fullness": DEFAULT_FULLNESS, "mood": DEFAULT_MOOD,
               "last_status_update": 0, "offline_fullness_remainder": 0.0,
               "offline_mood_remainder": 0.0}
    try:
        loaded = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            return default.copy()
        data = default.copy()
        data.update(loaded)
        data["intimacy"] = max(0, int(data.get("intimacy", 0)))
        # 飽食度與心情存檔資料防呆：限制在 0～100。
        for status_key, default_value in (("fullness", DEFAULT_FULLNESS), ("mood", DEFAULT_MOOD)):
            try:
                data[status_key] = max(0, min(100, int(data.get(status_key, default_value))))
            except (ValueError, TypeError):
                data[status_key] = default_value
        # 計算程式關閉期間經過的時間，並套用離線衰減。
        now = time.time()
        try:
            last_update = float(data.get("last_status_update", 0) or 0)
        except (ValueError, TypeError):
            last_update = 0
        try:
            fullness_remainder = max(0.0, float(data.get("offline_fullness_remainder", 0) or 0))
        except (ValueError, TypeError):
            fullness_remainder = 0.0
        try:
            mood_remainder = max(0.0, float(data.get("offline_mood_remainder", 0) or 0))
        except (ValueError, TypeError):
            mood_remainder = 0.0
        if last_update > 0 and now > last_update:
            elapsed_hours = (now - last_update) / 3600.0
            fullness_loss_exact = elapsed_hours * OFFLINE_FULLNESS_LOSS_PER_HOUR + fullness_remainder
            mood_loss_exact = elapsed_hours * OFFLINE_MOOD_LOSS_PER_HOUR + mood_remainder
            fullness_loss = int(fullness_loss_exact)
            mood_loss = int(mood_loss_exact)
            data["fullness"] = max(0, data["fullness"] - fullness_loss)
            data["mood"] = max(0, data["mood"] - mood_loss)
            data["offline_fullness_remainder"] = (fullness_loss_exact - fullness_loss) if data["fullness"] > 0 else 0.0
            data["offline_mood_remainder"] = (mood_loss_exact - mood_loss) if data["mood"] > 0 else 0.0
        else:
            data["offline_fullness_remainder"] = fullness_remainder
            data["offline_mood_remainder"] = mood_remainder
        data["last_status_update"] = now
        if not isinstance(data.get("achievements"), dict):
            data["achievements"] = {}
        if not isinstance(data.get("petting_reward_times"), list):
            data["petting_reward_times"] = []
        clean_times = []
        for value in data["petting_reward_times"]:
            try:
                clean_times.append(float(value))
            except (ValueError, TypeError):
                continue
        data["petting_reward_times"] = clean_times
        try:
            data["last_petting_reward"] = float(data.get("last_petting_reward", 0) or 0)
        except (ValueError, TypeError):
            data["last_petting_reward"] = 0
        # 開啟時先保存衰減後的新狀態，避免同一段離線時間被重複計算。
        save_persistent_data(data)
        return data
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return default.copy()

def save_persistent_data(data):
    """以暫存檔再替換方式儲存，降低寫入中斷造成存檔毀損的風險。"""
    try:
        SAVE_PATH.parent.mkdir(parents=True, exist_ok=True)
        temp_path = SAVE_PATH.with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(SAVE_PATH)
        return True
    except OSError:
        return False

def intimacy_level_and_progress(points):
    """目前採暫定公式：每級需求 100 + 20*(前一級)，回傳等級、當級進度、需求。"""
    level = 1
    remaining = max(0, int(points))
    while remaining >= LEVEL_BASE_REQUIREMENT + LEVEL_REQUIREMENT_STEP * (level - 1):
        remaining -= LEVEL_BASE_REQUIREMENT + LEVEL_REQUIREMENT_STEP * (level - 1)
        level += 1
    required = LEVEL_BASE_REQUIREMENT + LEVEL_REQUIREMENT_STEP * (level - 1)
    return level, remaining, required

def intimacy_title(level):
    if level <= 10: return "初識"
    if level <= 20: return "熟悉"
    if level <= 30: return "親近"
    if level <= 40: return "依戀"
    if level <= 70: return "摯愛"
    if level <= 99: return "靈魂小夥伴"
    if level <= 999: return "永恆羈絆"
    return "永不分離・永恆的愛"

class DesktopPet:
    def __init__(self, root):
        self.root = root
        self._icon_photo = None
        self.set_window_icon(self.root)
        self._update_busy = False
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=TRANSPARENT_COLOR)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)

        self.persistent_data = load_persistent_data()
        from datetime import datetime
        now_iso = datetime.now().isoformat(timespec="seconds")
        if not self.persistent_data.get("companionship_start"):
            self.persistent_data["companionship_start"] = now_iso
        if not self.persistent_data.get("pet_name"):
            from tkinter import simpledialog
            entered_name = simpledialog.askstring(
                "第一次見面", "想替卡be取什麼名字呢？", parent=self.root
            )
            self.persistent_data["pet_name"] = (entered_name or "卡be陪伴者").strip()[:20] or "卡be陪伴者"
        save_persistent_data(self.persistent_data)
        self.intimacy = int(self.persistent_data.get("intimacy", 0))
        self.intimacy_level, self.intimacy_progress, self.intimacy_required = intimacy_level_and_progress(self.intimacy)
        self.check_achievements()
        self.intimacy_window = None

        # 載入使用者提供的走路 GIF；寵物不再需要外部 pet.png。
        if WALK_GIF_PATH.is_file():
            self.walk_frames, self.walk_durations = load_gif_frames(
                WALK_GIF_PATH, description="走路動畫"
            )
        else:
            # 素材缺失時，以睡眠 GIF 首格作為可啟動備援；不假裝有走路動畫。
            fallback_path = next((path for path in SLEEP_GIF_PATHS.values() if path.is_file()), None)
            if fallback_path is None:
                raise FileNotFoundError("缺少 pet_walk.gif，且 ZIP 內沒有可用的睡眠 GIF 備援素材。")
            fallback_frames, _fallback_durations = load_gif_frames(fallback_path, "備援寵物圖片")
            self.walk_frames = [fallback_frames[0]]
            self.walk_durations = [1000]
            self.walk_asset_missing = True
        self.walk_asset_missing = getattr(self, "walk_asset_missing", False)
        self.walk_frame_index = 0
        self.walk_frame_elapsed = 0

        # 載入三階段睡眠 GIF；沿用原始 482×362 素材及透明背景。
        self.sleep_gifs = {
            stage: load_gif_frames(path, description=description)
            for stage, path, description in (
                ("light", SLEEP_GIF_PATHS["light"], "淺眠動畫"),
                ("sleep", SLEEP_GIF_PATHS["sleep"], "入眠動畫"),
                ("deep", SLEEP_GIF_PATHS["deep"], "深眠動畫"),
            )
        }
        # 使用使用者提供的兩份待機 GIF；蝴蝶 GIF 本身已包含眼睛追視效果。
        self.standby_gifs = {
            "butterfly": load_gif_frames(STANDBY_BUTTERFLY_GIF_PATH, "蝴蝶追視待機動畫"),
            "idle": load_gif_frames(STANDBY_IDLE_GIF_PATH, "普通待機動畫"),
            "sad": load_gif_frames(SAD_STANDBY_GIF_PATH, "傷心限定待機姿態"),
            "hungry": load_gif_frames(HUNGRY_STANDBY_GIF_PATH, "飢餓限定待機動畫"),
        }
        self.standby_active = False
        self.standby_type = None
        self.standby_elapsed_ms = 0
        self.standby_duration_ms = BUTTERFLY_DURATION_MS
        self.standby_frame_index = 0
        self.standby_frame_elapsed_ms = 0
        # 飢餓與低心情同時成立時，進入雙重低狀態並只抽選一次 50/50 動畫。
        self.dual_low_state_active = False
        self.dual_low_standby_type = None

        # 取走路 GIF 第一格分離身體與棒子；棒子維持固定，不播放旋轉動畫。
        self.base_body, self.base_stick, self.base_stick_bbox, self.original_size = (
            make_pet_layers(WALK_GIF_PATH)
        )

        self.scale_percent = load_saved_scale()
        self.scale = self.scale_percent / 100.0
        self.update_scaled_layers()

        # 額外透明活動空間：角色本體大小不變，讓彈跳、揮棒與愛心不會碰到畫布邊緣。
        self.update_animation_canvas_size()
        self.canvas = tk.Canvas(
            root,
            width=self.canvas_width,
            height=self.canvas_height,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0,
            bd=0
        )
        self.canvas.pack()
        self.image_item = self.canvas.create_image(0, 0, anchor="nw")

        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        self.x = max(0, (screen_w - self.canvas_width) // 2)
        self.y = max(0, screen_h - self.canvas_height - 80)

        self.direction = 1
        self.mode = "walk"
        self.mode_timer = 0
        self.frame = 0
        self.drag_start = None
        self.drag_moved = False
        self.mouse_down_pos = None
        self.petting_cooldown = 0
        self.petting_last_pos = None
        self.reaction_type = None
        self.reaction_timer = 0
        self.photo = None
        self.current_bob = 0
        self.current_stick_angle = 0

        # 餵食系統狀態：從存檔讀取，重新開啟不會重置。
        self.fullness = int(self.persistent_data.get("fullness", DEFAULT_FULLNESS))
        self.mood = int(self.persistent_data.get("mood", DEFAULT_MOOD))
        self.context_popup = None
        self.context_popup_widgets = []
        self.settings_fullness_bar = None
        self.settings_mood_bar = None
        self.is_feeding = False
        self.food_frames = []
        self.food_durations = []
        self.food_frame_index = 0
        self.food_frame_elapsed = 0
        self.current_food_key = None
        self.save_pet_status()

        # 睡眠系統狀態：淺眠 30 秒、入眠 30 秒、深眠隨機 2～5 分鐘。
        self.is_sleeping = False
        self.sleep_stage = None
        self.sleep_stage_elapsed_ms = 0
        self.sleep_frames = []
        self.sleep_durations = []
        self.sleep_frame_index = 0
        self.sleep_frame_elapsed = 0
        self.deep_sleep_duration_ms = 0
        self.auto_sleep_elapsed_ms = 0
        self.auto_sleep_check_interval_ms = random.randint(
            AUTO_SLEEP_CHECK_MIN_MS, AUTO_SLEEP_CHECK_MAX_MS
        )
        self.auto_sleep_cooldown_ms = 0
        self.woke_from_sleep_click = False
        # 隨機待機事件：心情正常時 50%普通待機、30%蝴蝶、20%睡眠；低於20時改為傷心待機。
        self.butterfly_event_elapsed_ms = 0
        self.butterfly_event_interval_ms = random.randint(AUTO_SLEEP_CHECK_MIN_MS, AUTO_SLEEP_CHECK_MAX_MS)

        # 餵食完成後的愛心特效
        self.heart_effect_items = []
        self.heart_effect_frame = 0

        self.canvas.bind("<Button-1>", self.start_drag)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.stop_drag)
        self.canvas.bind("<Motion>", self.check_petting)
        self.canvas.bind("<Button-3>", self.show_context_menu)

        self.create_settings_window()
        self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
        self.draw_walk_frame(self.walk_frames[self.walk_frame_index])
        self.root.after(FRAME_MS, self.animate)

    def update_scaled_layers(self):
        """依目前比例重新計算身體、棒子和棒子的位置。"""
        original_w, original_h = self.original_size
        new_size = (
            max(1, int(original_w * self.scale)),
            max(1, int(original_h * self.scale))
        )

        self.body = self.base_body.resize(new_size, Image.Resampling.LANCZOS)
        sx = new_size[0] / original_w
        sy = new_size[1] / original_h

        bx0, by0, bx1, by1 = self.base_stick_bbox
        stick_w = max(1, int((bx1 - bx0) * sx))
        stick_h = max(1, int((by1 - by0) * sy))
        self.stick = self.base_stick.resize(
            (stick_w, stick_h), Image.Resampling.LANCZOS
        )
        self.stick_box = (
            int(bx0 * sx),
            int(by0 * sy),
            stick_w,
            stick_h
        )
        self.width, self.height = new_size
        self.update_animation_canvas_size()

    def update_animation_canvas_size(self):
        """為動畫建立更大的透明畫布；不改變角色實際尺寸。"""
        # 四周保留約 45% 寵物寬度、55% 寵物高度，預留大幅揮棒及彈跳空間。
        self.animation_pad_x = max(12, int(self.width * 0.45))
        self.animation_pad_y = max(12, int(self.height * 0.55))
        self.canvas_width = self.width + self.animation_pad_x * 2
        self.canvas_height = self.height + self.animation_pad_y * 2

    def set_scale(self, percent, save=True):
        """即時更新寵物比例，並盡量維持寵物中心位置不變。"""
        percent = max(MIN_SCALE, min(MAX_SCALE, int(float(percent))))
        if percent == self.scale_percent:
            return

        center_x = self.x + self.canvas_width / 2
        center_y = self.y + self.canvas_height / 2

        self.scale_percent = percent
        self.scale = percent / 100.0
        self.update_scaled_layers()

        self.x = center_x - self.canvas_width / 2
        self.y = center_y - self.canvas_height / 2

        self.canvas.configure(width=self.canvas_width, height=self.canvas_height)
        self.canvas.coords(self.image_item, 0, 0)
        self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")

        if save:
            save_scale(percent)

        if self.is_feeding and self.food_frames:
            self.draw_food_frame(self.food_frames[self.food_frame_index])
        elif self.mode == "walk":
            self.draw_walk_frame(self.walk_frames[self.walk_frame_index])
        else:
            self.draw(self.current_bob, self.current_stick_angle)

    def set_window_icon(self, window):
        """設定 Windows EXE 圖示；在不支援 ICO 的環境則略過，不影響程式。"""
        try:
            if ICON_PATH.is_file():
                window.iconbitmap(default=str(ICON_PATH))
        except (tk.TclError, OSError):
            pass
        try:
            if ICON_PNG_PATH.is_file():
                icon_image = Image.open(ICON_PNG_PATH).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
                self._icon_photo = ImageTk.PhotoImage(icon_image)
                window.iconphoto(True, self._icon_photo)
        except (tk.TclError, OSError, ValueError):
            pass

    def create_settings_window(self):
        """建立粉筆手繪風控制面板，保留原本大小調整與收起功能。"""
        self.settings = tk.Toplevel(self.root)
        self.set_window_icon(self.settings)
        self.settings.title(f"卡be的小天地 · v{APP_VERSION}")
        self.settings.geometry("390x520+30+60")
        self.settings.resizable(False, False)
        self.settings.configure(bg=UI["window"])
        self.settings.attributes("-topmost", True)
        self.settings.protocol("WM_DELETE_WINDOW", self.hide_settings)

        outer = tk.Frame(self.settings, bg=UI["window"], padx=13, pady=12)
        outer.pack(fill="both", expand=True)

        # 標題區：放入寵物 GIF 第一格作為小裝飾。
        header = RoundedPanel(outer, 354, 96, fill=UI["cyan_light"], outline="#C7E8EF", radius=20, padding=10)
        header.pack(fill="x", pady=(0, 9))
        header_content = header.content
        header_text = tk.Frame(header_content, bg=UI["cyan_light"])
        header_text.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        tk.Label(
            header_text, text=f"{self.persistent_data.get('pet_name', '卡be')} 的小天地", bg=UI["cyan_light"], fg=UI["ink"],
            font=("Microsoft JhengHei", 16, "bold"), anchor="w"
        ).pack(anchor="w", pady=(5, 2))
        tk.Label(
            header_text, text="今天也要吃飽飽、開心玩耍 ✦", bg=UI["cyan_light"], fg=UI["muted"],
            font=("Microsoft JhengHei", 9), anchor="w"
        ).pack(anchor="w")
        preview = self.walk_frames[0].copy().resize((74, 56), Image.Resampling.LANCZOS)
        self.settings_pet_photo = ImageTk.PhotoImage(preview)
        tk.Label(header_content, image=self.settings_pet_photo, bg=UI["cyan_light"], bd=0).pack(side="right", padx=(2, 3))

        # 狀態卡片：兩條即時更新的粉筆進度條。
        status_card = RoundedPanel(outer, 354, 132, fill=UI["card"], radius=18, padding=12)
        status_card.pack(fill="x", pady=(0, 9))
        status_body = status_card.content
        tk.Label(
            status_body, text="✦  卡be 的今日狀態", bg=UI["card"], fg=UI["ink"],
            font=("Microsoft JhengHei", 10, "bold"), anchor="w"
        ).pack(fill="x", pady=(0, 7))
        self.settings_fullness_bar = ChalkProgress(status_body, "飽食度", UI["yellow"], self.fullness)
        self.settings_fullness_bar.pack(fill="x", pady=(0, 7))
        self.settings_mood_bar = ChalkProgress(status_body, "心情", UI["pink"], self.mood)
        self.settings_mood_bar.pack(fill="x")

        # 大小設定卡片。
        size_card = RoundedPanel(outer, 354, 168, fill=UI["card"], radius=18, padding=12)
        size_card.pack(fill="x", pady=(0, 9))
        size_body = size_card.content
        top_row = tk.Frame(size_body, bg=UI["card"])
        top_row.pack(fill="x", pady=(0, 1))
        tk.Label(
            top_row, text="☁  寵物大小", bg=UI["card"], fg=UI["ink"],
            font=("Microsoft JhengHei", 10, "bold")
        ).pack(side="left")
        self.scale_text = tk.StringVar(value=f"{self.scale_percent}%")
        tk.Label(
            top_row, textvariable=self.scale_text, bg=UI["yellow_light"], fg=UI["ink"],
            font=("Microsoft JhengHei", 9, "bold"), padx=9, pady=3
        ).pack(side="right")

        self.scale_var = tk.IntVar(value=self.scale_percent)
        slider = tk.Scale(
            size_body, from_=MIN_SCALE, to=MAX_SCALE, orient="horizontal",
            variable=self.scale_var, length=300, showvalue=False,
            resolution=1, command=self.on_slider_change,
            bg=UI["card"], fg=UI["muted"], troughcolor=UI["cyan_light"],
            activebackground=UI["cyan"], highlightthickness=0,
            bd=0, relief="flat", sliderrelief="flat",
            font=("Microsoft JhengHei", 9)
        )
        slider.pack(fill="x", pady=(0, 5))
        scale_labels = tk.Frame(size_body, bg=UI["card"])
        scale_labels.pack(fill="x")
        tk.Label(scale_labels, text=f"最小 {MIN_SCALE}%", bg=UI["card"], fg=UI["muted"], font=("Microsoft JhengHei", 8)).pack(side="left")
        tk.Label(scale_labels, text=f"最大 {MAX_SCALE}%", bg=UI["card"], fg=UI["muted"], font=("Microsoft JhengHei", 8)).pack(side="right")

        button_row = tk.Frame(size_body, bg=UI["card"])
        button_row.pack(fill="x", pady=(8, 0))
        self.make_soft_button(button_row, "恢復預設大小", self.reset_scale, bg=UI["yellow_light"], width=14).pack(side="left", padx=(0, 6))
        self.make_soft_button(button_row, "收起視窗", self.hide_settings, bg=UI["cyan_light"], width=14).pack(side="left")

        tk.Label(
            outer, text="♡  右鍵點擊卡be，可以餵食或安排睡眠  ♡",
            bg=UI["window"], fg=UI["muted"], font=("Microsoft JhengHei", 8)
        ).pack(pady=(1, 0))
        self.make_soft_button(outer, "♡  親密度・陪伴・成就", self.open_intimacy_window, bg=UI["pink_light"]).pack(fill="x", pady=(5, 0))
        if self.walk_asset_missing:
            tk.Label(outer, text="⚠ 測試 ZIP 缺少 pet_walk.gif，目前使用睡眠素材備援圖。", bg=UI["window"], fg="#B26A36", font=("Microsoft JhengHei", 8), wraplength=340).pack(pady=(4, 0))

    def add_intimacy(self, amount, source):
        if amount <= 0:
            return
        previous_level = self.intimacy_level
        self.intimacy += int(amount)
        self.persistent_data["intimacy"] = self.intimacy
        self.intimacy_level, self.intimacy_progress, self.intimacy_required = intimacy_level_and_progress(self.intimacy)
        save_persistent_data(self.persistent_data)
        self.check_achievements()
        if self.intimacy_window and self.intimacy_window.winfo_exists():
            self.refresh_intimacy_window()
        if self.intimacy_level > previous_level:
            self.start_heart_effect()

    def check_achievements(self):
        level, _progress, _required = intimacy_level_and_progress(int(self.persistent_data.get("intimacy", 0)))
        from datetime import datetime
        try:
            started = datetime.fromisoformat(self.persistent_data.get("companionship_start", ""))
            days = max(0, (datetime.now() - started).total_seconds() / 86400)
        except (ValueError, TypeError):
            days = 0
        achievements = self.persistent_data.setdefault("achievements", {})
        for key, achievement in ACHIEVEMENTS.items():
            unlocked = (level >= achievement.get("level", 10**12)) or (days >= achievement.get("days", 10**12))
            if unlocked and key not in achievements:
                achievements[key] = datetime.now().isoformat(timespec="seconds")
        self.persistent_data["intimacy"] = int(self.persistent_data.get("intimacy", 0))
        save_persistent_data(self.persistent_data)

    def companionship_elapsed(self):
        from datetime import datetime
        try:
            started = datetime.fromisoformat(self.persistent_data["companionship_start"])
            delta = max(0, int((datetime.now() - started).total_seconds()))
        except (KeyError, ValueError, TypeError):
            delta = 0
        days, rem = divmod(delta, 86400)
        hours, rem = divmod(rem, 3600)
        minutes = rem // 60
        return days, hours, minutes

    def open_intimacy_window(self):
        if self.intimacy_window is not None:
            try:
                if self.intimacy_window.winfo_exists():
                    self.intimacy_window.deiconify(); self.intimacy_window.lift(); self.refresh_intimacy_window(); return
            except tk.TclError:
                pass
        win = tk.Toplevel(self.settings)
        self.intimacy_window = win
        self.set_window_icon(win)
        win.title("KaBee・親密度與成就")
        win.geometry("600x500")
        win.minsize(560, 440)
        win.configure(bg=UI["window"])
        win.attributes("-topmost", True)
        win.protocol("WM_DELETE_WINDOW", lambda: (win.destroy(), setattr(self, "intimacy_window", None)))
        top = tk.Frame(win, bg=UI["cyan_light"], padx=14, pady=12)
        top.pack(fill="x", padx=12, pady=12)
        self.intimacy_summary = tk.Label(top, bg=UI["cyan_light"], fg=UI["ink"], font=("Microsoft JhengHei", 12, "bold"), justify="left", anchor="w")
        self.intimacy_summary.pack(fill="x")
        self.intimacy_progress_bar = ChalkProgress(top, "下一級進度", UI["pink"], 0, width=520)
        self.intimacy_progress_bar.pack(fill="x", pady=(8, 2))
        self.intimacy_companion_label = tk.Label(top, bg=UI["cyan_light"], fg=UI["muted"], font=("Microsoft JhengHei", 9), anchor="w")
        self.intimacy_companion_label.pack(fill="x", pady=(4, 0))
        body = tk.Frame(win, bg=UI["paper"], padx=12, pady=10)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        tk.Label(body, text="成就收藏", bg=UI["paper"], fg=UI["ink"], font=("Microsoft JhengHei", 11, "bold")).pack(anchor="w", pady=(0, 6))
        scroll_container = tk.Frame(body, bg=UI["paper"])
        scroll_container.pack(fill="both", expand=True)
        canvas = tk.Canvas(scroll_container, bg=UI["paper"], highlightthickness=0)
        scrollbar = tk.Scrollbar(scroll_container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        cards_frame = tk.Frame(canvas, bg=UI["paper"])
        canvas_window = canvas.create_window((0, 0), window=cards_frame, anchor="nw")
        cards_frame.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(canvas_window, width=e.width))
        self.achievement_cards_frame = cards_frame
        self.refresh_intimacy_window()

    def refresh_intimacy_window(self):
        win = self.intimacy_window
        if not win or not win.winfo_exists():
            return
        self.check_achievements()
        self.intimacy_level, self.intimacy_progress, self.intimacy_required = intimacy_level_and_progress(self.intimacy)
        self.intimacy_summary.configure(text=f"{self.persistent_data.get('pet_name','卡be陪伴者')}  ·  Lv.{self.intimacy_level} {intimacy_title(self.intimacy_level)}\n親密度：{self.intimacy}  |  下一級還需要 {self.intimacy_required-self.intimacy_progress} 點")
        self.intimacy_progress_bar.set_value(round(100*self.intimacy_progress/self.intimacy_required))
        days, hours, minutes = self.companionship_elapsed()
        self.intimacy_companion_label.configure(text=f"陪伴時間：{days} 天 {hours} 小時 {minutes} 分鐘\n初次相遇：{self.persistent_data.get('companionship_start','')[:10]}")
        frame = self.achievement_cards_frame
        for child in frame.winfo_children(): child.destroy()
        unlocked = self.persistent_data.get("achievements", {})
        for key, item in ACHIEVEMENTS.items():
            is_unlocked = key in unlocked
            color = UI["yellow_light"] if is_unlocked else UI["track"]
            card = tk.Frame(frame, bg=color, highlightthickness=1, highlightbackground=UI["line"], padx=10, pady=8)
            card.pack(fill="x", pady=4)
            title = item["title"] if is_unlocked else "🔒 未解鎖成就"
            condition = item["description"]
            tk.Label(card, text=("🏆 " if is_unlocked else "🔒 ")+title, bg=color, fg=UI["ink"], font=("Microsoft JhengHei", 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(card, text=condition, bg=color, fg=UI["muted"], font=("Microsoft JhengHei", 9), anchor="w").pack(fill="x")
            if is_unlocked:
                tk.Label(card, text="已解鎖："+unlocked[key][:10], bg=color, fg=UI["muted"], font=("Microsoft JhengHei", 8), anchor="w").pack(fill="x")

    def make_soft_button(self, parent, text, command, bg=None, width=None):
        """統一柔和按鈕外觀。"""
        return tk.Button(
            parent, text=text, command=command,
            bg=bg or UI["cyan_light"], fg=UI["ink"],
            activebackground=UI["cyan"], activeforeground=UI["ink"],
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=UI["line"], highlightcolor=UI["cyan"],
            cursor="hand2", padx=10, pady=7,
            font=("Microsoft JhengHei", 9, "bold"), width=width
        )

    def save_pet_status(self):
        """將目前飽食度與心情寫入永久存檔。"""
        if not hasattr(self, "persistent_data"):
            return
        self.persistent_data["fullness"] = max(0, min(100, int(self.fullness)))
        self.persistent_data["mood"] = max(0, min(100, int(self.mood)))
        self.persistent_data["last_status_update"] = time.time()
        save_persistent_data(self.persistent_data)

    def refresh_status_widgets(self):
        """同步更新狀態進度條，並立即保存飽食度與心情。"""
        self.save_pet_status()
        for widget, value in (
            (self.settings_fullness_bar, self.fullness),
            (self.settings_mood_bar, self.mood),
        ):
            if widget is not None and widget.winfo_exists():
                widget.set_value(value)
        for widget, value in getattr(self, "context_popup_widgets", []):
            try:
                if widget.winfo_exists():
                    widget.set_value(value())
            except (tk.TclError, AttributeError):
                continue

    def on_slider_change(self, value):
        percent = int(float(value))
        self.scale_text.set(f"{percent}%")
        self.set_scale(percent)

    def reset_scale(self):
        self.scale_var.set(DEFAULT_SCALE)
        self.set_scale(DEFAULT_SCALE)
        self.scale_text.set(f"{DEFAULT_SCALE}%")

    def hide_settings(self):
        self.settings.withdraw()

    def show_settings(self):
        self.settings.deiconify()
        self.settings.lift()
        self.settings.attributes("-topmost", True)
        self.scale_var.set(self.scale_percent)
        self.scale_text.set(f"{self.scale_percent}%")

    def show_context_menu(self, event):
        """以可愛的粉筆風小面板取代 Windows 預設右鍵選單。"""
        self.close_context_popup()
        popup = tk.Toplevel(self.root)
        self.context_popup = popup
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        popup.configure(bg=UI["window"])
        popup.bind("<Escape>", lambda _event: self.close_context_popup())

        width, height = 292, 560
        shell = tk.Canvas(popup, width=width, height=height, bg=UI["window"], bd=0, highlightthickness=0)
        shell.pack()
        draw_rounded_rect(shell, 1, 1, width - 1, height - 1, radius=22, fill=UI["paper"], outline=UI["cyan"], width=2)
        body = tk.Frame(shell, bg=UI["paper"], bd=0, highlightthickness=0)
        shell.create_window(13, 13, anchor="nw", window=body, width=width - 26, height=height - 26)

        header = tk.Frame(body, bg=UI["paper"])
        header.pack(fill="x", pady=(1, 7))
        mini = self.walk_frames[0].copy().resize((62, 47), Image.Resampling.LANCZOS)
        self.context_pet_photo = ImageTk.PhotoImage(mini)
        tk.Label(header, image=self.context_pet_photo, bg=UI["paper"], bd=0).pack(side="left", padx=(0, 8))
        title_box = tk.Frame(header, bg=UI["paper"])
        title_box.pack(side="left", fill="both", expand=True)
        tk.Label(title_box, text="卡be 的小窩", bg=UI["paper"], fg=UI["ink"], font=("Microsoft JhengHei", 13, "bold")).pack(anchor="w", pady=(5, 1))
        tk.Label(title_box, text="想跟我玩什麼呢？  ♡", bg=UI["paper"], fg=UI["muted"], font=("Microsoft JhengHei", 8)).pack(anchor="w")
        close_button = tk.Button(
            header, text="✕", command=self.close_context_popup,
            bg=UI["pink_light"], fg=UI["ink"], activebackground=UI["pink"],
            activeforeground=UI["ink"], relief="flat", bd=0, cursor="hand2",
            font=("Microsoft JhengHei", 10, "bold"), width=3, height=1
        )
        close_button.pack(side="right", padx=(4, 0), pady=(2, 0))

        status = RoundedPanel(body, 266, 130, fill=UI["cyan_light"], outline="#C7E8EF", radius=16, padding=10)
        status.pack(fill="x", pady=(0, 8))
        status_body = status.content
        tk.Label(status_body, text="✦ 今日狀態", bg=UI["cyan_light"], fg=UI["ink"], font=("Microsoft JhengHei", 9, "bold")).pack(anchor="w", pady=(0, 4))
        popup_fullness = ChalkProgress(status_body, "飽食度", UI["yellow"], self.fullness, width=235)
        popup_fullness.pack(fill="x", pady=(0, 5))
        popup_mood = ChalkProgress(status_body, "心情", UI["pink"], self.mood, width=235)
        popup_mood.pack(fill="x")
        self.context_popup_widgets = [
            (popup_fullness, lambda: self.fullness),
            (popup_mood, lambda: self.mood),
        ]

        tk.Label(body, text="今天想吃點什麼？", bg=UI["paper"], fg=UI["ink"], font=("Microsoft JhengHei", 10, "bold")).pack(anchor="w", pady=(1, 5))
        foods = [
            ("cookie", "🍪  吃餅乾", "+15 飽食度", UI["yellow_light"]),
            ("milk", "🍼  喝牛奶瓶", "+25 飽食度", UI["cyan_light"]),
            ("strawberry", "🍓  吃草莓", "+20 飽食度", UI["pink_light"]),
        ]
        for key, label, detail, color in foods:
            row = tk.Frame(body, bg=color, highlightthickness=1, highlightbackground=UI["line"], bd=0)
            row.pack(fill="x", pady=3)
            button = tk.Button(
                row, text=label, command=lambda food=key: self.select_food_from_popup(food),
                bg=color, fg=UI["ink"], activebackground=UI["cyan"], activeforeground=UI["ink"],
                relief="flat", bd=0, cursor="hand2", anchor="w",
                font=("Microsoft JhengHei", 10, "bold"), padx=12, pady=6
            )
            button.pack(side="left", fill="x", expand=True)
            tk.Label(row, text=detail, bg=color, fg=UI["muted"], font=("Microsoft JhengHei", 8)).pack(side="right", padx=8)

        # 睡眠與餵食放在同一個互動面板；睡著時則顯示喚醒按鈕。
        sleep_label = "☀️  喚醒卡be" if self.is_sleeping else "🌙  讓卡be睡覺"
        sleep_detail = "結束睡眠" if self.is_sleeping else "淺眠 → 入眠 → 深眠"
        sleep_row = tk.Frame(
            body, bg=UI["cyan_light"], highlightthickness=1,
            highlightbackground=UI["line"], bd=0
        )
        sleep_row.pack(fill="x", pady=(5, 3))
        tk.Button(
            sleep_row, text=sleep_label,
            command=self.wake_up_from_popup if self.is_sleeping else self.start_sleep_from_popup,
            bg=UI["cyan_light"], fg=UI["ink"], activebackground=UI["cyan"],
            activeforeground=UI["ink"], relief="flat", bd=0, cursor="hand2",
            anchor="w", font=("Microsoft JhengHei", 10, "bold"), padx=12, pady=6
        ).pack(side="left", fill="x", expand=True)
        tk.Label(
            sleep_row, text=sleep_detail, bg=UI["cyan_light"], fg=UI["muted"],
            font=("Microsoft JhengHei", 8)
        ).pack(side="right", padx=8)

        self.make_soft_button(body, "♡  親密度・陪伴・成就", self.open_intimacy_from_popup, bg=UI["pink_light"]).pack(fill="x", pady=(8, 4))
        action_row = tk.Frame(body, bg=UI["paper"])
        action_row.pack(fill="x", pady=(2, 0))
        self.make_soft_button(action_row, "⚙  設定", self.open_settings_from_popup, bg=UI["cyan_light"]).pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.make_soft_button(action_row, "✕  關閉寵物", self.quit, bg=UI["pink_light"]).pack(side="left", fill="x", expand=True)

        self.make_soft_button(
            body, f"↻  檢查更新 · v{APP_VERSION}", self.check_for_updates,
            bg=UI["yellow_light"]
        ).pack(fill="x", pady=(8, 0))

        popup.update_idletasks()
        screen_w = popup.winfo_screenwidth()
        screen_h = popup.winfo_screenheight()
        x = min(max(8, event.x_root + 8), screen_w - width - 8)
        y = min(max(8, event.y_root + 8), screen_h - height - 8)
        popup.geometry(f"{width}x{height}+{x}+{y}")
        popup.focus_force()

    def close_context_popup(self):
        popup = getattr(self, "context_popup", None)
        if popup is not None:
            try:
                if popup.winfo_exists():
                    popup.destroy()
            except tk.TclError:
                pass
        self.context_popup = None
        self.context_popup_widgets = []

    def select_food_from_popup(self, food_key):
        self.close_context_popup()
        self.feed(food_key)

    def start_sleep_from_popup(self):
        self.close_context_popup()
        self.start_sleep(manual=True)

    def wake_up_from_popup(self):
        self.close_context_popup()
        self.wake_up(reason="manual")

    def open_intimacy_from_popup(self):
        self.close_context_popup()
        self.open_intimacy_window()

    def open_settings_from_popup(self):
        self.close_context_popup()
        self.show_settings()

    def hide_settings(self):
        self.settings.withdraw()

    def show_settings(self):
        self.settings.deiconify()
        self.settings.lift()
        self.settings.attributes("-topmost", True)
        self.scale_var.set(self.scale_percent)
        self.scale_text.set(f"{self.scale_percent}%")
        self.refresh_status_widgets()

    def start_drag(self, event):
        # 點擊或拖曳睡著的卡be會先喚醒；這次操作不再額外觸發生氣。
        self.woke_from_sleep_click = self.is_sleeping
        if self.is_sleeping:
            self.wake_up(reason="interaction")

        # 記錄按下位置；只有真正拖曳才移動寵物，單純點擊則觸發生氣反應。
        self.drag_start = (event.x_root - self.x, event.y_root - self.y)
        self.mouse_down_pos = (event.x, event.y)
        self.drag_moved = False

    def drag(self, event):
        if self.drag_start:
            if self.mouse_down_pos:
                dx = event.x - self.mouse_down_pos[0]
                dy = event.y - self.mouse_down_pos[1]
                if abs(dx) + abs(dy) >= 6:
                    self.drag_moved = True
            if self.drag_moved:
                self.x = event.x_root - self.drag_start[0]
                self.y = event.y_root - self.drag_start[1]
                self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")

    def stop_drag(self, event):
        # 沒有移動超過門檻，代表是點擊而不是拖曳；喚醒當下不觸發生氣。
        if (
            self.drag_start and not self.drag_moved and not self.is_feeding
            and not self.woke_from_sleep_click
        ):
            self.angry_reaction()
        self.drag_start = None
        self.mouse_down_pos = None
        self.drag_moved = False
        self.woke_from_sleep_click = False

    def check_petting(self, event):
        """滑鼠在寵物上移動，視為撫摸；睡眠時不觸發撫摸反應。"""
        if self.is_sleeping:
            self.petting_last_pos = (event.x, event.y)
            return
        if self.is_feeding or self.drag_start or self.petting_cooldown > 0:
            self.petting_last_pos = (event.x, event.y)
            return
        current = (event.x, event.y)
        previous = self.petting_last_pos
        self.petting_last_pos = current
        if previous is None:
            return
        distance = abs(current[0] - previous[0]) + abs(current[1] - previous[1])
        if distance >= 7:
            self.petting_cooldown = 35  # 約 1.4 秒，避免同一次撫摸一直跳文字
            self.pet_reaction()

    def pet_reaction(self):
        """撫摸成功：開心彈跳、增加心情並出現愛心特效，不顯示文字。"""
        if self.is_feeding:
            return
        self.mood = min(100, self.mood + 5)
        self.refresh_status_widgets()
        self.start_happy_reaction()
        self.start_heart_effect()
        # 隱藏親密度獎勵：每次有效撫摸只抽一次，15% 機率 +15；每小時最多 4 次。
        now = time.time()
        reward_times = [t for t in self.persistent_data.get("petting_reward_times", []) if now-t < 3600]
        last_reward = float(self.persistent_data.get("last_petting_reward", 0) or 0)
        if now-last_reward >= PETTING_REWARD_COOLDOWN_SECONDS and len(reward_times) < PETTING_REWARD_MAX_PER_HOUR and random.random() < PETTING_REWARD_CHANCE:
            reward_times.append(now)
            self.persistent_data["petting_reward_times"] = reward_times
            self.persistent_data["last_petting_reward"] = now
            self.add_intimacy(PETTING_REWARD, "petting")
        else:
            self.persistent_data["petting_reward_times"] = reward_times
            save_persistent_data(self.persistent_data)

    def start_happy_reaction(self):
        """進入短暫開心反應。"""
        self.reaction_type = "happy"
        self.reaction_timer = 38
        self.mode = "idle"
        self.mode_timer = 0

    def angry_reaction(self):
        """單純點擊寵物時，進入短暫生氣反應並稍微降低心情。"""
        if self.is_feeding:
            return
        self.mood = max(0, self.mood - 2)
        self.refresh_status_widgets()
        self.reaction_type = "angry"
        self.reaction_timer = 32
        self.mode = "idle"
        self.mode_timer = 0

    def load_food_gif(self, food_key):
        """載入指定食物的 GIF 影格與播放時間。"""
        if food_key not in FOOD_GIF_PATHS:
            raise ValueError(f"未知的食物種類：{food_key}")

        gif_path = FOOD_GIF_PATHS[food_key]
        if not gif_path.is_file():
            raise FileNotFoundError(
                f"找不到進食動畫：{gif_path.name}\n"
                "請將三個進食 GIF 和 desktop_pet.py 放在同一個資料夾。"
            )

        frames = []
        durations = []
        with Image.open(gif_path) as gif:
            for frame_index in range(gif.n_frames):
                gif.seek(frame_index)
                frames.append(gif.convert("RGBA").copy())
                # GIF 若沒有記錄時間，預設以 100 毫秒播放
                durations.append(max(40, int(gif.info.get("duration", 100))))

        if not frames:
            raise ValueError(f"進食動畫沒有可播放的影格：{gif_path.name}")
        return frames, durations

    def feed(self, food_key):
        """開始播放食物動畫；若卡be正在睡覺，會先喚醒再餵食。"""
        if self.is_sleeping:
            self.wake_up(reason="feeding")
        if self.is_feeding:
            return False

        try:
            frames, durations = self.load_food_gif(food_key)
        except (OSError, ValueError) as error:
            from tkinter import messagebox
            messagebox.showerror("無法餵食", str(error), parent=self.root)
            return False

        self.food_frames = frames
        self.food_durations = durations
        self.food_frame_index = 0
        self.food_frame_elapsed = 0
        self.current_food_key = food_key
        self.is_feeding = True
        self.mode = "feeding"
        self.mode_timer = 0
        self.draw_food_frame(self.food_frames[0])
        return True

    def draw_walk_frame(self, frame):
        """顯示走路 GIF 目前影格；依行走方向自動左右翻轉。"""
        display_frame = frame.convert("RGBA").resize(
            (self.width, self.height), Image.Resampling.LANCZOS
        )
        if self.direction < 0:
            display_frame = ImageOps.mirror(display_frame)

        padded = Image.new("RGBA", (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        padded.alpha_composite(display_frame, (self.animation_pad_x, self.animation_pad_y))
        display_image = rgba_to_chromakey(padded)
        self.photo = ImageTk.PhotoImage(display_image)
        self.canvas.itemconfig(self.image_item, image=self.photo)

    def draw_food_frame(self, frame):
        """將 GIF 影格縮放至目前寵物大小，再顯示於透明桌面視窗。"""
        display_frame = frame.convert("RGBA").resize(
            (self.width, self.height), Image.Resampling.LANCZOS
        )
        if self.direction < 0:
            display_frame = ImageOps.mirror(display_frame)

        padded = Image.new("RGBA", (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        padded.alpha_composite(display_frame, (self.animation_pad_x, self.animation_pad_y))
        display_image = rgba_to_chromakey(padded)
        self.photo = ImageTk.PhotoImage(display_image)
        self.canvas.itemconfig(self.image_item, image=self.photo)

    def finish_food_animation(self):
        """完成進食：增加飽食度、切回待機，並開始愛心特效。"""
        food_key = getattr(self, "current_food_key", None)
        gain = FOOD_FULLNESS_GAIN.get(food_key, 0)
        self.fullness = min(100, self.fullness + gain)
        self.mood = min(100, self.mood + FOOD_MOOD_GAIN.get(food_key, 0))
        self.refresh_status_widgets()
        self.add_intimacy(FEED_INTIMACY_GAIN, "feeding")

        self.is_feeding = False
        self.food_frames = []
        self.food_durations = []
        self.food_frame_index = 0
        self.food_frame_elapsed = 0
        self.mode = "celebrating"
        self.mode_timer = 0
        self.start_heart_effect()
        self.current_food_key = None

    def start_sleep(self, manual=False):
        """開始睡眠流程：淺眠 30 秒 → 入眠 30 秒 → 深眠隨機 2～5 分鐘。"""
        if self.is_feeding or self.is_sleeping:
            return False

        self.is_sleeping = True
        self.reaction_type = None
        self.reaction_timer = 0
        self.clear_heart_effect()
        self.mode = "sleeping"
        self.mode_timer = 0
        self.auto_sleep_elapsed_ms = 0
        self.set_sleep_stage("light")
        return True

    def set_sleep_stage(self, stage):
        """切換睡眠階段並重設該階段 GIF 與計時器。"""
        frames, durations = self.sleep_gifs[stage]
        self.sleep_stage = stage
        self.sleep_frames = frames
        self.sleep_durations = durations
        self.sleep_frame_index = 0
        self.sleep_frame_elapsed = 0
        self.sleep_stage_elapsed_ms = 0

        if stage == "deep":
            self.deep_sleep_duration_ms = random.randint(
                DEEP_SLEEP_MIN_MS, DEEP_SLEEP_MAX_MS
            )
        else:
            self.deep_sleep_duration_ms = 0

        self.draw_sleep_frame(self.sleep_frames[0])

    def draw_sleep_frame(self, frame):
        """把睡眠 GIF 縮放到寵物大小，置中放入加大的透明畫布。"""
        display_frame = frame.convert("RGBA").resize(
            (self.width, self.height), Image.Resampling.LANCZOS
        )
        if self.direction < 0:
            display_frame = ImageOps.mirror(display_frame)

        padded = Image.new(
            "RGBA", (self.canvas_width, self.canvas_height), (0, 0, 0, 0)
        )
        padded.alpha_composite(
            display_frame, (self.animation_pad_x, self.animation_pad_y)
        )
        display_image = rgba_to_chromakey(padded)
        self.photo = ImageTk.PhotoImage(display_image)
        self.canvas.itemconfig(self.image_item, image=self.photo)

    def update_sleep_animation(self):
        """播放當前睡眠 GIF，並依固定秒數切換階段或自動醒來。"""
        if not self.is_sleeping:
            return

        self.sleep_stage_elapsed_ms += FRAME_MS
        if (
            self.sleep_stage == "light"
            and self.sleep_stage_elapsed_ms >= SLEEP_STAGE_DURATION_MS["light"]
        ):
            self.set_sleep_stage("sleep")
        elif (
            self.sleep_stage == "sleep"
            and self.sleep_stage_elapsed_ms >= SLEEP_STAGE_DURATION_MS["sleep"]
        ):
            self.set_sleep_stage("deep")
        elif (
            self.sleep_stage == "deep"
            and self.sleep_stage_elapsed_ms >= self.deep_sleep_duration_ms
        ):
            self.wake_up(reason="timer")
            return

        self.sleep_frame_elapsed += FRAME_MS
        while self.sleep_frame_elapsed >= self.sleep_durations[self.sleep_frame_index]:
            self.sleep_frame_elapsed -= self.sleep_durations[self.sleep_frame_index]
            self.sleep_frame_index = (self.sleep_frame_index + 1) % len(self.sleep_frames)
        self.draw_sleep_frame(self.sleep_frames[self.sleep_frame_index])

    def wake_up(self, reason="manual"):
        """結束睡眠並回到待機；喚醒後 5 分鐘內不會再次自動入睡。"""
        if not self.is_sleeping:
            return False

        self.is_sleeping = False
        self.sleep_stage = None
        self.sleep_frames = []
        self.sleep_durations = []
        self.sleep_frame_index = 0
        self.sleep_frame_elapsed = 0
        self.sleep_stage_elapsed_ms = 0
        self.deep_sleep_duration_ms = 0
        self.mode = "idle"
        self.mode_timer = 0
        self.reaction_type = None
        self.reaction_timer = 0
        self.auto_sleep_elapsed_ms = 0
        self.auto_sleep_check_interval_ms = random.randint(
            AUTO_SLEEP_CHECK_MIN_MS, AUTO_SLEEP_CHECK_MAX_MS
        )
        self.auto_sleep_cooldown_ms = SLEEP_WAKE_COOLDOWN_MS

        bob = (2 + abs(math.sin(self.frame * 0.13)) * 4) * self.scale / 0.22
        self.current_bob = bob
        self.current_stick_angle = 0
        self.draw(bob, 0)
        return True

    def update_auto_sleep(self):
        """待機狀態優先順序：雙重低狀態 > 飢餓 > 低心情 > 原本隨機待機。"""
        if self.auto_sleep_cooldown_ms > 0:
            self.auto_sleep_cooldown_ms = max(0, self.auto_sleep_cooldown_ms - FRAME_MS)

        if (self.is_feeding or self.is_sleeping or self.reaction_timer > 0
                or self.mode not in ("walk", "idle") or self.heart_effect_items or self.drag_start):
            return False

        hungry = self.fullness <= HUNGER_STANDBY_THRESHOLD
        sad = self.mood < LOW_MOOD_THRESHOLD
        special_type = None

        # 兩個條件同時成立：首次進入時 50/50 抽選，之後固定循環被抽中的 GIF，避免閃爍。
        if hungry and sad:
            if not self.dual_low_state_active:
                self.dual_low_state_active = True
                self.dual_low_standby_type = random.choice(("hungry", "sad"))
            special_type = self.dual_low_standby_type
        else:
            self.dual_low_state_active = False
            self.dual_low_standby_type = None
            if hungry:
                special_type = "hungry"
            elif sad:
                special_type = "sad"

        # 低狀態動畫專屬待機：不抽普通待機、蝴蝶或自動睡眠事件，且持續循環。
        if special_type is not None:
            # 保留走路動畫；走路結束進入 idle 後，立即切換專屬待機。
            if self.mode == "walk":
                return False
            if not self.standby_active or self.standby_type != special_type:
                self.start_standby_gif(special_type)
            self.standby_frame_elapsed_ms += FRAME_MS
            frames, durations = self.standby_gifs[special_type]
            while self.standby_frame_elapsed_ms >= durations[self.standby_frame_index]:
                self.standby_frame_elapsed_ms -= durations[self.standby_frame_index]
                self.standby_frame_index = (self.standby_frame_index + 1) % len(frames)
            self.draw_standby_gif_frame(frames[self.standby_frame_index])
            return False

        # 條件解除時，清除先前的專屬待機，回到一般待機系統。
        if self.standby_active and self.standby_type in ("hungry", "sad"):
            self.standby_active = False
            self.standby_type = None
            self.standby_elapsed_ms = 0
            self.standby_frame_index = 0
            self.standby_frame_elapsed_ms = 0
            self.mode = "idle"
            self.mode_timer = 0

        if self.standby_active:
            self.standby_elapsed_ms += FRAME_MS
            self.standby_frame_elapsed_ms += FRAME_MS
            frames, durations = self.standby_gifs[self.standby_type]
            while self.standby_frame_elapsed_ms >= durations[self.standby_frame_index]:
                self.standby_frame_elapsed_ms -= durations[self.standby_frame_index]
                self.standby_frame_index = (self.standby_frame_index + 1) % len(frames)
            if self.standby_elapsed_ms >= self.standby_duration_ms:
                self.standby_active = False
                self.standby_type = None
                self.standby_elapsed_ms = 0
                self.standby_frame_index = 0
                self.standby_frame_elapsed_ms = 0
                self.mode = "idle"
                self.mode_timer = 0
            else:
                self.draw_standby_gif_frame(frames[self.standby_frame_index])
            return False

        if self.auto_sleep_cooldown_ms > 0:
            return False

        self.butterfly_event_elapsed_ms += FRAME_MS
        if self.butterfly_event_elapsed_ms < self.butterfly_event_interval_ms:
            return False

        self.butterfly_event_elapsed_ms = 0
        self.butterfly_event_interval_ms = random.randint(
            AUTO_SLEEP_CHECK_MIN_MS, AUTO_SLEEP_CHECK_MAX_MS
        )
        roll = random.random()
        if roll < NORMAL_IDLE_EVENT_CHANCE:
            self.start_standby_gif("idle")
        elif roll < NORMAL_IDLE_EVENT_CHANCE + BUTTERFLY_EVENT_CHANCE:
            self.start_standby_gif("butterfly")
        else:
            self.start_sleep(manual=False)
            return True
        return False

    def start_standby_gif(self, standby_type):
        """開始播放指定待機姿態，並依使用者設定大小顯示。"""
        if standby_type not in self.standby_gifs:
            return
        self.standby_active = True
        self.standby_type = standby_type
        self.standby_elapsed_ms = 0
        self.standby_duration_ms = (
            0 if standby_type in ("sad", "hungry") else BUTTERFLY_DURATION_MS
        )
        self.standby_frame_index = 0
        self.standby_frame_elapsed_ms = 0
        self.mode = "idle"
        self.mode_timer = 0
        frames, _durations = self.standby_gifs[standby_type]
        self.draw_standby_gif_frame(frames[0])

    def draw_standby_gif_frame(self, frame):
        """待機動畫依使用者設定的寵物尺寸縮放，並放入透明留白畫布中。"""
        rgba = frame.convert("RGBA")

        # 關鍵修正：不可使用整個 canvas 尺寸縮放待機 GIF。
        # canvas 四周包含預留的動畫空間，若將 GIF 填滿 canvas，
        # 待機角色會比平常走路/待機角色放大。
        display_frame = rgba.resize(
            (self.width, self.height), Image.Resampling.LANCZOS
        )

        padded = Image.new("RGBA", (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        padded.alpha_composite(display_frame, (self.animation_pad_x, self.animation_pad_y))
        display_image = rgba_to_chromakey(padded)
        self.photo = ImageTk.PhotoImage(display_image)
        self.canvas.itemconfig(self.image_item, image=self.photo)

    def start_heart_effect(self):
        """在寵物上方產生三顆往上飄的愛心。"""
        self.clear_heart_effect()
        self.heart_effect_frame = 0
        font_size = max(12, int(24 * self.scale / 0.22))
        positions = [
            (self.animation_pad_x + self.width * 0.32, self.animation_pad_y + self.height * 0.34),
            (self.animation_pad_x + self.width * 0.50, self.animation_pad_y + self.height * 0.22),
            (self.animation_pad_x + self.width * 0.68, self.animation_pad_y + self.height * 0.34),
        ]
        for x, y in positions:
            item = self.canvas.create_text(
                x, y, text="♥", fill="#ff6b9d",
                font=("Segoe UI Symbol", font_size, "bold")
            )
            self.heart_effect_items.append({"id": item, "x": x, "y": y})

    def update_heart_effect(self):
        """逐格移動及淡化愛心；結束後清除 Canvas 物件。"""
        if not self.heart_effect_items:
            return

        self.heart_effect_frame += 1
        colors = ["#ff6b9d", "#ff8fb3", "#ffb3c8", "#ffd0dd"]
        color_index = min(self.heart_effect_frame // 6, len(colors) - 1)
        rise = max(0.8, 1.8 * self.scale / 0.22)

        for heart in self.heart_effect_items:
            heart["y"] -= rise
            self.canvas.coords(heart["id"], heart["x"], heart["y"])
            self.canvas.itemconfig(heart["id"], fill=colors[color_index])

        if self.heart_effect_frame >= 24:
            self.clear_heart_effect()

    def clear_heart_effect(self):
        for heart in self.heart_effect_items:
            self.canvas.delete(heart["id"])
        self.heart_effect_items = []
        self.heart_effect_frame = 0

    def _post_to_ui(self, callback):
        """背景更新工作回傳 UI 時，若視窗已關閉則安靜結束。"""
        try:
            self.root.after(0, callback)
        except tk.TclError:
            pass

    def get_update_manifest_url(self):
        """讀取同資料夾更新設定；找不到時使用 EXE 內建設定。"""
        config_path = UPDATE_CONFIG_PATH if UPDATE_CONFIG_PATH.is_file() else BUNDLED_UPDATE_CONFIG
        try:
            config = json.loads(config_path.read_text(encoding="utf-8-sig"))
            return str(config.get("manifest_url", "")).strip()
        except (OSError, json.JSONDecodeError, AttributeError):
            return ""

    def check_for_updates(self):
        """背景檢查更新，不阻塞桌面寵物動畫。"""
        if self._update_busy:
            return
        manifest_url = self.get_update_manifest_url()
        if not manifest_url:
            from tkinter import messagebox
            messagebox.showinfo(
                "版本更新",
                "目前尚未設定公開更新來源。\n\n"
                "若要啟用自動更新，請先依發佈說明建立 GitHub Releases 更新來源。",
                parent=self.root
            )
            return
        self._update_busy = True
        threading.Thread(
            target=self._check_update_worker,
            args=(manifest_url,), daemon=True
        ).start()

    def _check_update_worker(self, manifest_url):
        try:
            manifest = load_update_manifest(manifest_url)
            self._post_to_ui(lambda result=manifest: self._update_check_finished(result, None))
        except Exception as error:
            message = str(error)
            self._post_to_ui(lambda text=message: self._update_check_finished(None, text))

    def _update_check_finished(self, manifest, error):
        self._update_busy = False
        if error:
            from tkinter import messagebox
            messagebox.showerror("檢查更新失敗", f"無法取得更新資訊：\n{error}", parent=self.root)
            return

        if not is_newer_version(APP_VERSION, manifest["version"]):
            from tkinter import messagebox
            messagebox.showinfo(
                "版本更新",
                f"目前已是最新版本 v{APP_VERSION}。",
                parent=self.root
            )
            return

        from tkinter import messagebox
        notes = manifest.get("release_notes") or "這次更新包含錯誤修正與功能改善。"
        should_update = messagebox.askyesno(
            "發現新版本",
            f"發現卡be 桌面寵物 v{manifest['version']}！\n\n"
            f"目前版本：v{APP_VERSION}\n新版本：v{manifest['version']}\n\n"
            f"更新內容：\n{notes}\n\n是否下載並安裝更新？",
            parent=self.root
        )
        if should_update:
            self._start_update_download(manifest)

    def _start_update_download(self, manifest):
        if self._update_busy:
            return
        self._update_busy = True
        update_dir = DATA_DIR / "updates"
        destination = update_dir / f"KaBee_{manifest['version']}_{uuid4().hex}.exe"
        threading.Thread(
            target=self._update_download_worker,
            args=(manifest, destination), daemon=True
        ).start()

    def _update_download_worker(self, manifest, destination):
        try:
            downloaded = download_verified_update(
                manifest["download_url"], manifest["sha256"], destination
            )
            self._post_to_ui(lambda: self._update_download_finished(downloaded, manifest["sha256"], None))
        except Exception as error:
            message = str(error)
            self._post_to_ui(lambda text=message: self._update_download_finished(None, None, text))

    def _update_download_finished(self, downloaded_path, expected_sha256, error):
        self._update_busy = False
        from tkinter import messagebox
        if error:
            messagebox.showerror("更新下載失敗", f"更新沒有套用，原版本保持不變。\n\n{error}", parent=self.root)
            return

        # 開發版（.py）無法自動覆蓋執行中的 Python；先放到下載資料夾供人工安裝。
        if not getattr(sys, "frozen", False) or os.name != "nt":
            downloads = Path.home() / "Downloads"
            downloads.mkdir(parents=True, exist_ok=True)
            target = downloads / "KaBeeDesktopPet_new.exe"
            try:
                if target.exists():
                    target.unlink()
                Path(downloaded_path).replace(target)
            except OSError as copy_error:
                messagebox.showerror("更新檔已下載", f"無法移到下載資料夾：{copy_error}\n\n檔案位置：{downloaded_path}", parent=self.root)
                return
            messagebox.showinfo(
                "更新檔已下載",
                f"目前是 Python 開發模式，無法自動替換 EXE。\n\n更新檔已存放於：\n{target}",
                parent=self.root
            )
            return

        try:
            self._schedule_windows_update(Path(downloaded_path), expected_sha256)
        except Exception as update_error:
            messagebox.showerror(
                "無法套用更新",
                f"更新檔已下載並通過 SHA-256 驗證，但無法啟動替換程序。\n\n{update_error}",
                parent=self.root
            )
            return
        self.quit()

    def _schedule_windows_update(self, staged_exe, expected_sha256):
        """等待主程式退出，再替換 EXE 並重新啟動。"""
        from base64 import b64encode

        script = WINDOWS_UPDATE_SCRIPT.read_text(encoding="utf-8-sig")
        encoded_script = b64encode(script.encode("utf-16le")).decode("ascii")
        powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        environment = os.environ.copy()
        environment.update(
            KABEE_UPDATE_TARGET=str(Path(sys.executable).resolve()),
            KABEE_UPDATE_STAGED=str(Path(staged_exe).resolve()),
            KABEE_UPDATE_SHA256=expected_sha256,
            KABEE_UPDATE_PID=str(os.getpid()),
        )
        subprocess.Popen(
            [str(powershell), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded_script],
            cwd=str(DATA_DIR), env=environment, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            close_fds=True
        )

    def quit(self):
        # 關閉程式前再保存一次，避免最後一次狀態變更遺失。
        self.save_pet_status()
        self.close_context_popup()
        self.root.destroy()

    def draw(self, bob, stick_angle):
        # 使用加大的透明畫布；棒子固定角度，只讓身體上下彈跳，徹底取消棒子旋轉。
        frame = Image.new("RGBA", (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        frame.alpha_composite(self.body, (self.animation_pad_x, self.animation_pad_y))

        bx, by, bw, bh = self.stick_box
        paste_x = int(self.animation_pad_x + bx)
        paste_y = int(self.animation_pad_y + by)
        frame.alpha_composite(self.stick, (paste_x, paste_y))

        output = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        output.alpha_composite(frame, (0, -int(bob)))

        if self.direction < 0:
            output = ImageOps.mirror(output)

        display_image = rgba_to_chromakey(output)
        self.photo = ImageTk.PhotoImage(display_image)
        self.canvas.itemconfig(self.image_item, image=self.photo)

    def animate(self):
        self.frame += 1

        # 進食期間優先播放 GIF，不執行走路／待機繪圖，避免兩種動畫互相覆蓋
        if self.is_feeding:
            self.food_frame_elapsed += FRAME_MS
            current_duration = self.food_durations[self.food_frame_index]
            if self.food_frame_elapsed >= current_duration:
                self.food_frame_elapsed = 0
                next_index = self.food_frame_index + 1
                if next_index >= len(self.food_frames):
                    self.finish_food_animation()
                else:
                    self.food_frame_index = next_index
                    self.draw_food_frame(self.food_frames[self.food_frame_index])

            self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
            self.root.after(FRAME_MS, self.animate)
            return

        if self.is_sleeping:
            self.update_sleep_animation()
            self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
            self.root.after(FRAME_MS, self.animate)
            return

        if self.petting_cooldown > 0:
            self.petting_cooldown -= 1

        # 自動睡眠：日常走路／待機期間每隔隨機時間進行一次機率判斷。
        if self.update_auto_sleep():
            self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
            self.root.after(FRAME_MS, self.animate)
            return

        if self.standby_active:
            self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
            self.root.after(FRAME_MS, self.animate)
            return

        # 愛心特效獨立更新，不影響既有走路及待機動畫
        if self.heart_effect_items:
            self.update_heart_effect()
            if not self.heart_effect_items and self.mode == "celebrating":
                self.mode = "idle"
                self.mode_timer = 0

        # 開心／生氣反應播放期間，暫停走路，使用原有身體與棒子素材做動作變化。
        if self.reaction_timer > 0 and self.reaction_type:
            self.reaction_timer -= 1
            bob_base = (2 + abs(math.sin(self.frame * 0.13)) * 4) * self.scale / 0.22
            if self.reaction_type == "happy":
                bob = bob_base + abs(math.sin(self.frame * 0.42)) * 8 * self.scale / 0.22
                stick_angle = 0
            else:  # angry
                bob = bob_base + abs(math.sin(self.frame * 0.55)) * 3 * self.scale / 0.22
                stick_angle = 0
            self.current_bob = bob
            self.current_stick_angle = stick_angle
            self.draw(bob, stick_angle)
            if self.reaction_timer <= 0:
                self.reaction_type = None
                self.mode = "idle"
                self.mode_timer = 0
            self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
            self.root.after(FRAME_MS, self.animate)
            return

        if self.mode == "walk":
            self.x += WALK_SPEED * self.direction

            screen_w = self.root.winfo_screenwidth()
            if self.x <= 0:
                self.x = 0
                self.direction = 1
            elif self.x + self.canvas_width >= screen_w:
                self.x = screen_w - self.canvas_width
                self.direction = -1

            self.mode_timer += 1
            if self.mode_timer > random.randint(90, 150):
                self.mode = "idle"
                self.mode_timer = 0

            if self.mode == "walk":
                # 走路時播放使用者提供的 GIF，時間依 GIF 各影格設定。
                self.walk_frame_elapsed += FRAME_MS
                while self.walk_frame_elapsed >= self.walk_durations[self.walk_frame_index]:
                    self.walk_frame_elapsed -= self.walk_durations[self.walk_frame_index]
                    self.walk_frame_index = (self.walk_frame_index + 1) % len(self.walk_frames)
                self.draw_walk_frame(self.walk_frames[self.walk_frame_index])
            else:
                # 待機時只做身體輕微彈跳，棒子保持固定。
                bob = (2 + abs(math.sin(self.frame * 0.13)) * 4) * self.scale / 0.22
                stick_angle = 0
                self.current_bob = bob
                self.current_stick_angle = stick_angle
                self.draw(bob, stick_angle)

        else:
            self.mode_timer += 1
            bob = (2 + abs(math.sin(self.frame * 0.13)) * 4) * self.scale / 0.22
            stick_angle = 0

            if self.mode_timer > 100:
                self.mode = "walk"
                self.mode_timer = 0
                self.walk_frame_index = 0
                self.walk_frame_elapsed = 0

            self.current_bob = bob
            self.current_stick_angle = stick_angle
            self.draw(bob, stick_angle)

        self.root.geometry(f"{self.canvas_width}x{self.canvas_height}+{int(self.x)}+{int(self.y)}")
        self.root.after(FRAME_MS, self.animate)


if __name__ == "__main__":
    window = tk.Tk()
    try:
        app = DesktopPet(window)
        window.mainloop()
    except Exception as error:
        # 顯示容易看懂的錯誤訊息，避免視窗瞬間消失
        try:
            import tkinter.messagebox as messagebox
            messagebox.showerror(f"{APP_NAME} 啟動失敗", str(error))
        finally:
            window.destroy()
