import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex, platform

BG = get_color_from_hex("#0f1318")
CARD = get_color_from_hex("#181e28")
ACCENT = get_color_from_hex("#3b82f6")
GREEN = get_color_from_hex("#22c55e")
PURPLE = get_color_from_hex("#8b5cf6")
DANGER = get_color_from_hex("#ef4444")
SUBTLE = get_color_from_hex("#242c3b")
TEXT = get_color_from_hex("#f1f5f9")
MUTED = get_color_from_hex("#94a3b8")
WARN = get_color_from_hex("#f59e0b")

Window.clearcolor = BG

SHIZUKU_PKG = "moe.shizuku.privileged.api"
APP_ID = "org.gamestretch.gamestretch"


def get_favorites_path(app):
    return Path(app.user_data_dir) / "favorites.json"


def load_favorites(app):
    path = get_favorites_path(app)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def save_favorites(app, items):
    try:
        path = get_favorites_path(app)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass



def ensure_storage_access():
    """True, если можно читать Download/. Иначе открывает запрос доступа."""
    if platform != "android":
        return True
    try:
        from jnius import autoclass

        if autoclass("android.os.Build$VERSION").SDK_INT < 30:
            from android.permissions import Permission, check_permission, request_permissions

            if check_permission(Permission.READ_EXTERNAL_STORAGE):
                return True
            request_permissions([Permission.READ_EXTERNAL_STORAGE])
            return False
        if autoclass("android.os.Environment").isExternalStorageManager():
            return True
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        Intent = autoclass("android.content.Intent")
        Settings = autoclass("android.provider.Settings")
        Uri = autoclass("android.net.Uri")
        intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
        intent.setData(Uri.parse("package:" + activity.getPackageName()))
        activity.startActivity(intent)
    except Exception as exc:
        print("storage access:", exc)
    return False


def is_package_installed(pkg):
    if platform != "android":
        return False
    try:
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        pm = PythonActivity.mActivity.getPackageManager()
        pm.getPackageInfo(pkg, 0)
        return True
    except Exception:
        return False


def find_rish_path(app):
    """Checks app storage and common locations where Shizuku rish may be exported."""
    candidates = [
        Path(app.user_data_dir) / "rish",
        Path("/sdcard/Download/rish"),
        Path("/sdcard/Shizuku/rish"),
        Path("/sdcard/rish"),
    ]
    for p in candidates:
        try:
            if p.exists():
                return str(p)
        except Exception:
            pass
    return None


def run_via_shizuku_rish(app, command):
    """Runs a shell command via Shizuku's exported rish script (requires rish_shizuku.dex alongside)."""
    if platform != "android":
        return False, "Демо-режим: Shizuku/rish работает только на Android."
    rish = find_rish_path(app)
    if not rish:
        return (
            False,
            "Файл rish не найден. Экспортируйте rish и rish_shizuku.dex из Shizuku "
            "в Download/ (или скопируйте команду вручную).",
        )
    rish_dir = os.path.dirname(rish)
    dex_path = os.path.join(rish_dir, "rish_shizuku.dex")
    if not os.path.exists(dex_path):
        return (
            False,
            f"Рядом с rish нет rish_shizuku.dex ({rish_dir}). "
            "Поместите оба файла в одну папку или скопируйте команду вручную.",
        )

    # Android 14+ не загружает dex с правом записи, а на /sdcard chmod не работает,
    # поэтому копируем оба файла в приватную папку и делаем dex только для чтения.
    try:
        private = Path(app.user_data_dir) / "rish_bin"
        private.mkdir(parents=True, exist_ok=True)
        new_dex = private / "rish_shizuku.dex"
        if new_dex.exists():
            new_dex.unlink()
        shutil.copyfile(rish, private / "rish")
        shutil.copyfile(dex_path, new_dex)
        os.chmod(new_dex, 0o400)
        rish, rish_dir = str(private / "rish"), str(private)
    except Exception as exc:
        return False, f"Не удалось скопировать rish: {exc}"

    env = os.environ.copy()
    env["RISH_APPLICATION_ID"] = APP_ID
    try:
        res = subprocess.run(
            ["sh", rish, "-c", command],
            cwd=rish_dir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            text=True,
        )
        if res.returncode == 0:
            return True, "Команда выполнена через Shizuku (rish)."
        return False, (res.stderr or res.stdout or "Ошибка rish.").strip()
    except Exception as exc:
        return False, f"Ошибка rish: {exc}"


def get_installed_apps():
    """Returns sorted list of (label, package_name) for launchable apps on Android."""
    if platform != "android":
        return [
            ("Minecraft Bedrock", "com.mojang.minecraftpe"),
            ("Standoff 2", "com.axlebolt.standoff2"),
            ("PUBG Mobile", "com.tencent.ig"),
            ("Free Fire", "com.dts.freefireth"),
            ("Call of Duty Mobile", "com.activision.callofduty.shooter"),
            ("Roblox", "com.roblox.client"),
            ("Brawl Stars", "com.supercell.brawlstars"),
        ]

    apps = []
    try:
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")

        activity = PythonActivity.mActivity
        pm = activity.getPackageManager()
        my_pkg = activity.getPackageName()

        intent = Intent(Intent.ACTION_MAIN, None)
        intent.addCategory(Intent.CATEGORY_LAUNCHER)
        resolved = pm.queryIntentActivities(intent, 0)

        seen = set()
        for i in range(resolved.size()):
            info = resolved.get(i)
            pkg = info.activityInfo.packageName
            if pkg == my_pkg or pkg in seen:
                continue
            seen.add(pkg)
            try:
                label = str(info.loadLabel(pm))
            except Exception:
                label = pkg
            apps.append((label, pkg))

        apps.sort(key=lambda item: item[0].lower())
    except Exception:
        pass
    return apps


def launch_package(package_name, split_screen=True):
    """Launches any installed app/game without Root."""
    if platform != "android":
        return False, f"Демо-режим: запуск {package_name} работает только на Android."

    try:
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")

        activity = PythonActivity.mActivity
        pm = activity.getPackageManager()
        intent = pm.getLaunchIntentForPackage(package_name)

        if intent is None:
            return False, f"Приложение не найдено ({package_name})."

        flags = Intent.FLAG_ACTIVITY_NEW_TASK
        if split_screen:
            # Do NOT add FLAG_ACTIVITY_MULTIPLE_TASK so games don't crash or duplicate
            flags |= Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT
        intent.addFlags(flags)

        activity.startActivity(intent)
        if split_screen:
            return True, "Запущено рядом (Split-Screen)."
        return True, "Запущено."
    except Exception as exc:
        return False, f"Ошибка запуска: {exc}"


def is_in_multi_window():
    if platform != "android":
        return False
    try:
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        return bool(PythonActivity.mActivity.isInMultiWindowMode())
    except Exception:
        return False


class CardBox(BoxLayout):
    def __init__(self, bg_color=CARD, radius=dp(14), padding=dp(14), spacing=dp(8), **kwargs):
        super().__init__(orientation="vertical", padding=padding, spacing=spacing, **kwargs)
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            Color(*bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[radius])
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size


class RoundedButton(Button):
    def __init__(self, bg_color=ACCENT, radius=dp(10), **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = TEXT
        self.bold = True
        self._bg_color = bg_color
        self._radius = radius
        with self.canvas.before:
            Color(*self._bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size


class StretchPreviewWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.stretch_factor = 1.33
        self.size_hint_y = None
        self.height = dp(108)
        self.bind(pos=self.redraw, size=self.redraw)

    def set_stretch(self, factor):
        self.stretch_factor = factor
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*get_color_from_hex("#0a0d12"))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])

            cx = self.x + self.width / 2
            cy = self.y + self.height / 2

            base_h = self.height * 0.50
            base_w = base_h
            Color(0.58, 0.64, 0.72, 0.35)
            Line(
                rectangle=(cx - base_w / 2, cy - base_h / 2, base_w, base_h),
                width=dp(1.2),
            )

            stretched_w = min(self.width * 0.88, base_w * self.stretch_factor)
            Color(0.13, 0.77, 0.37, 0.35)
            Rectangle(pos=(cx - stretched_w / 2, cy - base_h / 2), size=(stretched_w, base_h))
            Color(0.13, 0.77, 0.37, 1.0)
            Line(
                rectangle=(cx - stretched_w / 2, cy - base_h / 2, stretched_w, base_h),
                width=dp(1.8),
            )


class GameStretchApp(App):
    def build(self):
        self.title = "Game Stretch (All Games + Shizuku)"
        self.stretch_value = 1.33
        self.all_apps = get_installed_apps()
        self.favorites = load_favorites(self)
        self.shizuku_installed = is_package_installed(SHIZUKU_PKG)

        scroll = ScrollView(size_hint=(1, 1))
        root = BoxLayout(
            orientation="vertical",
            padding=dp(16),
            spacing=dp(12),
            size_hint_y=None,
        )
        root.bind(minimum_height=root.setter("height"))

        # Header
        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(58), spacing=dp(2))
        title_lbl = Label(
            text="Game Stretch • Все игры",
            font_size="22sp",
            bold=True,
            color=TEXT,
            halign="left",
            valign="middle",
        )
        title_lbl.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        header.add_widget(title_lbl)

        sub_lbl = Label(
            text="Split-Screen (без Root) + поддержка Shizuku (rish)",
            font_size="12sp",
            color=MUTED,
            halign="left",
            valign="middle",
        )
        sub_lbl.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        header.add_widget(sub_lbl)
        root.add_widget(header)

        # Preview card
        preview_card = CardBox()
        p_title = Label(
            text="Визуальный предпросмотр растяга",
            font_size="15sp",
            bold=True,
            color=TEXT,
            size_hint_y=None,
            height=dp(22),
            halign="left",
        )
        p_title.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        preview_card.add_widget(p_title)

        self.preview = StretchPreviewWidget()
        preview_card.add_widget(self.preview)

        self.ratio_lbl = Label(
            text="Коэффициент: 1.33×  (4:3 — классический)",
            font_size="13sp",
            bold=True,
            color=GREEN,
            size_hint_y=None,
            height=dp(22),
            halign="left",
        )
        self.ratio_lbl.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        preview_card.add_widget(self.ratio_lbl)

        self.slider = Slider(min=1.0, max=2.0, value=1.33, step=0.01, size_hint_y=None, height=dp(32))
        self.slider.bind(value=self.on_slider_change)
        preview_card.add_widget(self.slider)

        preset_grid = GridLayout(cols=4, spacing=dp(6), size_hint_y=None, height=dp(38))
        for text, val in [("16:9", 1.0), ("16:10", 1.15), ("4:3", 1.33), ("1:1", 1.77)]:
            btn = RoundedButton(text=text, font_size="12sp", bg_color=SUBTLE)
            btn.bind(on_release=lambda _b, v=val: self.set_preset(v))
            preset_grid.add_widget(btn)
        preview_card.add_widget(preset_grid)

        self.split_tip_lbl = Label(
            text="Рекомендуемая доля окна игры в Split-Screen: ~75%",
            font_size="11sp",
            color=MUTED,
            size_hint_y=None,
            height=dp(20),
            halign="left",
        )
        self.split_tip_lbl.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        preview_card.add_widget(self.split_tip_lbl)
        root.add_widget(preview_card)

        # Shizuku helper card
        shizuku_card = CardBox(bg_color=get_color_from_hex("#1b1a2a"))
        sh_title = Label(
            text="Режим Shizuku (для игр без Split-Screen)",
            font_size="14sp",
            bold=True,
            color=TEXT,
            size_hint_y=None,
            height=dp(22),
            halign="left",
        )
        sh_title.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        shizuku_card.add_widget(sh_title)

        sh_state = (
            "Shizuku найден на устройстве."
            if self.shizuku_installed
            else "Shizuku не обнаружен (установите из Play / GitHub)."
        )
        self.sh_state_lbl = Label(
            text=(
                f"{sh_state} Позволяет через rish + rish_shizuku.dex "
                "включать Split-Screen даже для игр, которые его блокируют."
            ),
            font_size="11sp",
            color=MUTED,
            size_hint_y=None,
            height=dp(36),
            halign="left",
        )
        self.sh_state_lbl.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        shizuku_card.add_widget(self.sh_state_lbl)

        self.sh_cmd_input = TextInput(
            text="settings put global force_resizable_activities 1",
            readonly=True,
            multiline=False,
            background_color=BG,
            foreground_color=TEXT,
            font_size="11sp",
            size_hint_y=None,
            height=dp(36),
            padding=[dp(8), dp(8)],
        )
        shizuku_card.add_widget(self.sh_cmd_input)

        sh_btns = GridLayout(cols=2, spacing=dp(6), size_hint_y=None, height=dp(40))
        open_sh_btn = RoundedButton(text="Открыть Shizuku", font_size="12sp", bg_color=PURPLE)
        open_sh_btn.bind(on_release=lambda _b: self.on_open_shizuku())
        sh_btns.add_widget(open_sh_btn)

        force_mw_btn = RoundedButton(text="Включить Split для всех", font_size="11sp", bg_color=ACCENT)
        force_mw_btn.bind(on_release=lambda _b: self.on_shizuku_cmd("settings put global force_resizable_activities 1"))
        sh_btns.add_widget(force_mw_btn)
        shizuku_card.add_widget(sh_btns)

        sh_btns2 = GridLayout(cols=2, spacing=dp(6), size_hint_y=None, height=dp(40))
        copy_sh_btn = RoundedButton(text="Копировать команду", font_size="12sp", bg_color=SUBTLE)
        copy_sh_btn.bind(on_release=lambda _b: self.copy_text(self.sh_cmd_input.text))
        sh_btns2.add_widget(copy_sh_btn)

        reset_sh_btn = RoundedButton(text="Отключить Split-форс", font_size="11sp", bg_color=DANGER)
        reset_sh_btn.bind(on_release=lambda _b: self.on_shizuku_cmd("settings put global force_resizable_activities 0"))
        sh_btns2.add_widget(reset_sh_btn)
        shizuku_card.add_widget(sh_btns2)

        root.add_widget(shizuku_card)

        # Status line
        self.status_lbl = Label(
            text="Выберите игру ниже, чтобы открыть её в режиме разделения экрана.",
            font_size="12sp",
            color=MUTED,
            size_hint_y=None,
            height=dp(34),
            halign="left",
        )
        self.status_lbl.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        root.add_widget(self.status_lbl)

        # Favorites card
        fav_card = CardBox()
        fav_title = Label(
            text="Избранные игры",
            font_size="15sp",
            bold=True,
            color=TEXT,
            size_hint_y=None,
            height=dp(22),
            halign="left",
        )
        fav_title.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        fav_card.add_widget(fav_title)
        self.fav_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.fav_list.bind(minimum_height=self.fav_list.setter("height"))
        fav_card.add_widget(self.fav_list)
        root.add_widget(fav_card)

        # All apps card
        apps_card = CardBox()
        apps_header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(28), spacing=dp(8))
        apps_title = Label(
            text="Все установленные игры и приложения",
            font_size="14sp",
            bold=True,
            color=TEXT,
            halign="left",
            valign="middle",
        )
        apps_title.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
        apps_header.add_widget(apps_title)

        refresh_btn = RoundedButton(
            text="Обновить",
            font_size="11sp",
            bg_color=SUBTLE,
            size_hint_x=None,
            width=dp(82),
        )
        refresh_btn.bind(on_release=lambda _b: self.refresh_apps())
        apps_header.add_widget(refresh_btn)
        apps_card.add_widget(apps_header)

        self.search_input = TextInput(
            hint_text="Поиск игры по названию или пакету...",
            multiline=False,
            background_color=BG,
            foreground_color=TEXT,
            hint_text_color=MUTED,
            cursor_color=TEXT,
            font_size="13sp",
            size_hint_y=None,
            height=dp(40),
            padding=[dp(10), dp(10)],
        )
        self.search_input.bind(text=lambda _i, _v: self.render_apps())
        apps_card.add_widget(self.search_input)

        self.apps_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.apps_list.bind(minimum_height=self.apps_list.setter("height"))
        apps_card.add_widget(self.apps_list)
        root.add_widget(apps_card)

        self.render_favorites()
        self.render_apps()

        scroll.add_widget(root)
        return scroll

    def set_preset(self, value):
        self.slider.value = value

    def on_slider_change(self, _instance, value):
        self.stretch_value = round(value, 2)
        self.preview.set_stretch(self.stretch_value)

        if self.stretch_value <= 1.05:
            name = "без растяга"
        elif self.stretch_value <= 1.22:
            name = "лёгкий (16:10)"
        elif self.stretch_value <= 1.45:
            name = "4:3 — классический"
        elif self.stretch_value <= 1.65:
            name = "5:4 — сильный"
        else:
            name = "1:1 — максимальный"

        self.ratio_lbl.text = f"Коэффициент: {self.stretch_value:.2f}×  ({name})"
        share = max(50, min(90, int(round(100 / self.stretch_value))))
        self.split_tip_lbl.text = f"Рекомендуемая доля окна игры в Split-Screen: ~{share}%"

    def copy_text(self, text):
        try:
            Clipboard.copy(text)
            self.status_lbl.color = GREEN
            self.status_lbl.text = "Команда скопирована в буфер обмена."
        except Exception as exc:
            self.status_lbl.color = WARN
            self.status_lbl.text = f"Ошибка копирования: {exc}"

    def on_open_shizuku(self):
        ok, msg = launch_package(SHIZUKU_PKG, split_screen=False)
        self.status_lbl.color = GREEN if ok else WARN
        self.status_lbl.text = msg

    def on_shizuku_cmd(self, cmd):
        self.sh_cmd_input.text = cmd
        if not ensure_storage_access():
            self.show_status(False, "Разрешите доступ к файлам и нажмите кнопку ещё раз.")
            return
        self.show_status(True, "Выполняю… подтвердите запрос Shizuku, если появится.")

        def work():
            ok, msg = run_via_shizuku_rish(self, cmd)
            Clock.schedule_once(lambda _dt: self.show_status(ok, msg))

        threading.Thread(target=work, daemon=True).start()

    def show_status(self, ok, msg):
        self.status_lbl.color = GREEN if ok else WARN
        self.status_lbl.text = msg

    def refresh_apps(self):
        self.all_apps = get_installed_apps()
        self.render_apps()
        self.status_lbl.color = GREEN
        self.status_lbl.text = f"Найдено приложений: {len(self.all_apps)}"

    def toggle_favorite(self, label, pkg):
        entry = {"label": label, "pkg": pkg}
        if any(item["pkg"] == pkg for item in self.favorites):
            self.favorites = [item for item in self.favorites if item["pkg"] != pkg]
        else:
            self.favorites.append(entry)
        save_favorites(self, self.favorites)
        self.render_favorites()
        self.render_apps()

    def on_launch(self, pkg, label):
        ok, msg = launch_package(pkg, split_screen=True)
        if ok and not is_in_multi_window():
            self.status_lbl.color = WARN
            self.status_lbl.text = f"{label}: сначала откройте Game Stretch в разделении экрана."
        elif ok:
            self.status_lbl.color = GREEN
            self.status_lbl.text = f"{label}: {msg}"
        else:
            self.status_lbl.color = WARN
            self.status_lbl.text = msg

    def _build_app_row(self, label, pkg, is_fav):
        row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(44))

        name_btn = Button(
            text=label,
            halign="left",
            valign="middle",
            background_normal="",
            background_color=SUBTLE,
            color=TEXT,
            font_size="13sp",
            shorten=True,
            shorten_from="right",
            padding=[dp(10), 0],
        )
        name_btn.bind(size=lambda s, _: setattr(s, "text_size", (s.width - dp(12), None)))
        name_btn.bind(on_release=lambda _b, p=pkg, l=label: self.on_launch(p, l))
        row.add_widget(name_btn)

        fav_btn = RoundedButton(
            text="★" if is_fav else "☆",
            font_size="16sp",
            bg_color=ACCENT if is_fav else SUBTLE,
            size_hint_x=None,
            width=dp(42),
        )
        fav_btn.bind(on_release=lambda _b, l=label, p=pkg: self.toggle_favorite(l, p))
        row.add_widget(fav_btn)

        launch_btn = RoundedButton(
            text="Старт",
            font_size="12sp",
            bg_color=GREEN,
            size_hint_x=None,
            width=dp(64),
        )
        launch_btn.bind(on_release=lambda _b, p=pkg, l=label: self.on_launch(p, l))
        row.add_widget(launch_btn)
        return row

    def render_favorites(self):
        self.fav_list.clear_widgets()
        if not self.favorites:
            empty = Label(
                text="Нажмите ☆ рядом с любой игрой, чтобы закрепить её здесь.",
                font_size="12sp",
                color=MUTED,
                size_hint_y=None,
                height=dp(26),
                halign="left",
            )
            empty.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
            self.fav_list.add_widget(empty)
            return
        for item in self.favorites:
            self.fav_list.add_widget(self._build_app_row(item["label"], item["pkg"], True))

    def render_apps(self):
        self.apps_list.clear_widgets()
        query = self.search_input.text.strip().lower()
        fav_pkgs = {item["pkg"] for item in self.favorites}

        filtered = [
            (label, pkg)
            for label, pkg in self.all_apps
            if not query or query in label.lower() or query in pkg.lower()
        ]
        for label, pkg in filtered[:60]:
            self.apps_list.add_widget(self._build_app_row(label, pkg, pkg in fav_pkgs))

        if not filtered:
            empty = Label(
                text="Ничего не найдено.",
                font_size="12sp",
                color=MUTED,
                size_hint_y=None,
                height=dp(26),
                halign="left",
            )
            empty.bind(size=lambda s, _: setattr(s, "text_size", (s.width, None)))
            self.apps_list.add_widget(empty)



    def on_resume(self):
        self.shizuku_installed = is_package_installed(SHIZUKU_PKG)
        sh_state = (
            "Shizuku найден на устройстве."
            if self.shizuku_installed
            else "Shizuku не обнаружен (установите из Play / GitHub)."
        )
        self.sh_state_lbl.text = (
            f"{sh_state} Позволяет через rish + rish_shizuku.dex "
            "включать Split-Screen даже для игр, которые его блокируют."
        )
        return True

if __name__ == "__main__":
    GameStretchApp().run()
