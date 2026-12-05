import os
import random
import time
import unicodedata

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.slider import Slider
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.uix.floatlayout import FloatLayout
from kivy.utils import platform

try:
    import arabic_reshaper
except Exception:
    arabic_reshaper = None

AUDIO_EXTS = (".mp3", ".wav", ".ogg")
PURPLE = (0.59, 0.28, 1, 1)
DARK = (0.035, 0.035, 0.07, 0.94)
PANEL = (0.08, 0.08, 0.14, 0.90)
WHITE = (1, 1, 1, 1)
GRAY = (0.72, 0.72, 0.80, 1)

def fa(value):
    value = str(value)
    if not arabic_reshaper:
        return value
    try:
        shaped = arabic_reshaper.reshape(value)
        def direction(ch):
            b = unicodedata.bidirectional(ch)
            if b in ("R", "AL", "AN"): return "R"
            if b in ("L", "EN"): return "L"
            return None
        chars = list(shaped)
        dirs = [direction(c) for c in chars]
        for i in range(len(chars)):
            if dirs[i] is not None: continue
            left = next((dirs[j] for j in range(i-1, -1, -1) if dirs[j]), None)
            right = next((dirs[j] for j in range(i+1, len(chars)) if dirs[j]), None)
            dirs[i] = left or right or "L"
        runs = []
        for c, d in zip(chars, dirs):
            if runs and runs[-1][0] == d: runs[-1][1].append(c)
            else: runs.append((d, [c]))
        out = []
        for d, group in reversed(runs):
            if d == "R":
                clusters = []
                for c in group:
                    if unicodedata.combining(c) and clusters: clusters[-1] += c
                    else: clusters.append(c)
                out.extend(reversed(clusters))
            else: out.extend(group)
        return "".join(out)
    except Exception:
        return value

class AndroidAudio:
    """Playback through Android MediaPlayer; no desktop pygame dependency."""
    def __init__(self):
        self.player = None
        self.path = None

    def load(self, path):
        self.stop()
        from jnius import autoclass
        MediaPlayer = autoclass("android.media.MediaPlayer")
        self.player = MediaPlayer()
        self.player.setDataSource(path)
        self.player.prepare()
        self.path = path
        return self.duration()

    def play(self):
        if self.player: self.player.start()

    def pause(self):
        if self.player and self.player.isPlaying(): self.player.pause()

    def stop(self):
        if self.player:
            try: self.player.stop()
            except Exception: pass
            try: self.player.release()
            except Exception: pass
        self.player = None
        self.path = None

    def duration(self):
        return self.player.getDuration() / 1000.0 if self.player else 0

    def position(self):
        return self.player.getCurrentPosition() / 1000.0 if self.player else 0

    def seek(self, seconds):
        if self.player:
            self.player.seekTo(int(seconds * 1000))

    def set_volume(self, value):
        if self.player: self.player.setVolume(value, value)

    def is_playing(self):
        try: return bool(self.player and self.player.isPlaying())
        except Exception: return False

class NeonMusicApp(App):
    title = "NEON MUSIC 14.0"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.playlist = []
        self.index = -1
        self.mode = "عادی"
        self.duration = 0
        self.audio = AndroidAudio()
        self.paused = False
        self.seeking = False
        self.root_dir = "/storage/emulated/0"
        self.song_label = None
        self.status_label = None
        self.time_label = None
        self.progress = None
        self.play_button = None
        self.volume_slider = None
        self.list_popup = None

    def build(self):
        Window.clearcolor = (0.02, 0.02, 0.04, 1)
        base = FloatLayout()
        bg_path = os.path.join(os.path.dirname(__file__), "پس زمینه.jpg")
        if os.path.exists(bg_path):
            bg = Image(source=bg_path, allow_stretch=True, keep_ratio=False)
            base.add_widget(bg)
        main = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(7))
        with main.canvas.before:
            Color(*DARK)
            self.bg_rect = Rectangle(pos=main.pos, size=main.size)
        main.bind(pos=self._update_bg, size=self._update_bg)
        base.add_widget(main)

        header = self.panel(BoxLayout(orientation="vertical", size_hint_y=None, height=dp(112), padding=dp(8)))
        header.add_widget(self.label("NEON MUSIC", 32, PURPLE, True))
        header.add_widget(self.label("PREMIUM MUSIC EXPERIENCE", 13, GRAY))
        main.add_widget(header)

        album = self.panel(BoxLayout(orientation="vertical", size_hint_y=None, height=dp(180), padding=dp(8)))
        album.add_widget(self.label("♫", 62, PURPLE, True))
        self.song_label = self.label("هنوز آهنگی انتخاب نشده", 20, WHITE, True)
        album.add_widget(self.song_label)
        album.add_widget(self.label("NEON MUSIC PLAYER", 13, GRAY))
        main.add_widget(album)

        prog = self.panel(BoxLayout(orientation="vertical", size_hint_y=None, height=dp(90), padding=dp(8)))
        self.time_label = self.label("00:00 / 00:00", 16, GRAY, True)
        prog.add_widget(self.time_label)
        self.progress = Slider(min=0, max=100, value=0)
        self.progress.bind(on_touch_down=self.seek_start, on_touch_up=self.seek_end)
        prog.add_widget(self.progress)
        main.add_widget(prog)

        controls = self.panel(BoxLayout(orientation="vertical", size_hint_y=None, height=dp(142), padding=dp(8), spacing=dp(6)))
        row = BoxLayout(spacing=dp(6))
        row.add_widget(self.btn("⏮", self.previous, 0.22))
        self.play_button = self.btn("▶", self.toggle_play, 0.40, PURPLE)
        row.add_widget(self.play_button)
        row.add_widget(self.btn("⏭", self.next_track, 0.22))
        controls.add_widget(row)
        volrow = BoxLayout(spacing=dp(8))
        volrow.add_widget(self.label("🔊 صدا", 15, WHITE))
        self.volume_slider = Slider(min=0, max=1, value=0.7)
        self.volume_slider.bind(value=self.change_volume)
        volrow.add_widget(self.volume_slider)
        controls.add_widget(volrow)
        main.add_widget(controls)

        modes = self.panel(BoxLayout(orientation="vertical", size_hint_y=None, height=dp(92), padding=dp(6)))
        modes.add_widget(self.label("حالت پخش", 18, PURPLE, True))
        self.mode_spinner = Spinner(text=fa("عادی"), values=[fa(x) for x in ["عادی", "تکرار همه", "تکرار یک آهنگ", "پخش تکی", "تصادفی"]], size_hint=(1, None), height=dp(42))
        self.mode_spinner.bind(text=self.change_mode)
        modes.add_widget(self.mode_spinner)
        main.add_widget(modes)

        bottom = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(5))
        bottom.add_widget(self.btn("📂 پوشه", self.choose_folder))
        bottom.add_widget(self.btn("🎵 لیست", self.open_playlist))
        bottom.add_widget(self.btn("🔍 جستجو", self.search_song))
        main.add_widget(bottom)

        self.status_label = self.label("آماده پخش", 14, (0.22, 0.9, 0.55, 1))
        main.add_widget(self.status_label)
        Clock.schedule_interval(self.update_player, 0.4)
        if platform == "android":
            self.request_storage_permission()
        return base

    def _update_bg(self, widget, *_):
        self.bg_rect.pos = widget.pos
        self.bg_rect.size = widget.size

    def request_storage_permission(self):
        try:
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.READ_EXTERNAL_STORAGE, Permission.WRITE_EXTERNAL_STORAGE])
        except Exception:
            pass

    def label(self, text, size=16, color=WHITE, bold=False):
        return Label(text=fa(text), font_size=dp(size), color=color, bold=bold, halign="center", valign="middle")

    def panel(self, widget):
        with widget.canvas.before:
            Color(*PANEL)
            rect = Rectangle(pos=widget.pos, size=widget.size)
        widget.bind(pos=lambda w, *_: setattr(rect, "pos", w.pos), size=lambda w, *_: setattr(rect, "size", w.size))
        return widget

    def btn(self, text, callback, width=1, color=(0.13, 0.13, 0.22, 1)):
        b = Button(text=fa(text), size_hint_x=width, background_normal="", background_down="", background_color=color, color=WHITE, font_size=dp(17))
        b.bind(on_release=lambda *_: callback())
        return b

    def status(self, text):
        if self.status_label: self.status_label.text = fa(text)

    def choose_folder(self):
        chooser = FileChooserListView(path=self.root_dir, dirselect=True, filters=["*.mp3", "*.wav", "*.ogg"], multiselect=False)
        box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8))
        box.add_widget(chooser)
        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        popup = Popup(title=fa("انتخاب پوشه"), content=box, size_hint=(0.95, 0.9))
        actions.add_widget(self.btn("افزودن فایل‌های این پوشه", lambda: self.add_folder(chooser.path)))
        actions.add_widget(self.btn("بستن", popup.dismiss))
        box.add_widget(actions)
        popup.open()

    def add_folder(self, folder):
        count = 0
        for current, dirs, files in os.walk(folder):
            for name in files:
                if name.lower().endswith(AUDIO_EXTS):
                    path = os.path.join(current, name)
                    if path not in self.playlist:
                        self.playlist.append(path)
                        count += 1
        self.status(f"{count} آهنگ اضافه شد؛ مجموع: {len(self.playlist)}")
        if self.list_popup and self.list_popup.content:
            self.refresh_list()

    def open_playlist(self):
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8))
        self.list_view = FileChooserListView(path=self.root_dir, filters=["*.mp3", "*.wav", "*.ogg"], dirselect=False)
        # Display playlist as selectable buttons, rather than a filesystem picker.
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.gridlayout import GridLayout
        scroll = ScrollView()
        self.list_items = GridLayout(cols=1, size_hint_y=None, spacing=dp(4))
        self.list_items.bind(minimum_height=self.list_items.setter("height"))
        scroll.add_widget(self.list_items)
        self.list_box.add_widget(scroll)
        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(5))
        actions.add_widget(self.btn("▶ پخش انتخابی", self.play_selected))
        actions.add_widget(self.btn("❌ حذف", self.remove_selected))
        actions.add_widget(self.btn("🗑 پاک کردن", self.clear_playlist))
        self.list_box.add_widget(actions)
        self.list_popup = Popup(title=fa("فهرست موسیقی"), content=self.list_box, size_hint=(0.95, 0.88))
        self.selected_index = None
        self.refresh_list()
        self.list_popup.open()

    def refresh_list(self):
        if not hasattr(self, "list_items"): return
        self.list_items.clear_widgets()
        for i, path in enumerate(self.playlist):
            prefix = "▶ " if i == self.index else ""
            b = self.btn(prefix + os.path.basename(path), lambda n=i: self.select_index(n), 1, PURPLE if i == self.index else (0.12,0.12,0.2,1))
            b.size_hint_y = None
            b.height = dp(45)
            self.list_items.add_widget(b)

    def select_index(self, index):
        self.selected_index = index
        self.play_song(index)

    def play_selected(self):
        if self.selected_index is not None:
            self.play_song(self.selected_index)

    def remove_selected(self):
        i = self.selected_index
        if i is None or not (0 <= i < len(self.playlist)): return
        if i == self.index:
            self.stop()
            self.index = -1
            self.song_label.text = fa("آهنگی انتخاب نشده")
        elif i < self.index:
            self.index -= 1
        self.playlist.pop(i)
        self.selected_index = None
        self.refresh_list()

    def clear_playlist(self):
        self.stop()
        self.playlist.clear()
        self.index = -1
        self.duration = 0
        self.song_label.text = fa("فهرست خالی است")
        self.refresh_list()

    def play_song(self, index):
        if not (0 <= index < len(self.playlist)): return
        try:
            self.index = index
            path = self.playlist[index]
            self.duration = self.audio.load(path)
            self.audio.set_volume(self.volume_slider.value)
            self.audio.play()
            self.paused = False
            self.play_button.text = "⏸"
            self.song_label.text = fa(os.path.basename(path))
            self.status("در حال پخش")
            self.refresh_list()
        except Exception as e:
            self.status("خطا در پخش؛ بررسی دسترسی یا فرمت فایل")
            print("Playback error:", repr(e))

    def toggle_play(self):
        if self.paused:
            self.audio.play()
            self.paused = False
            self.play_button.text = "⏸"
        elif self.audio.is_playing():
            self.audio.pause()
            self.paused = True
            self.play_button.text = "▶"
        elif self.playlist:
            self.play_song(0 if self.index < 0 else self.index)
        else:
            self.choose_folder()

    def stop(self):
        self.audio.stop()
        self.paused = False
        self.play_button.text = "▶"
        self.progress.value = 0
        self.time_label.text = "00:00 / 00:00"

    def next_track(self):
        if not self.playlist: return
        if self.mode == "تصادفی" and len(self.playlist) > 1:
            choices = [i for i in range(len(self.playlist)) if i != self.index]
            self.play_song(random.choice(choices))
        elif self.index + 1 < len(self.playlist):
            self.play_song(self.index + 1)
        elif self.mode == "تکرار همه":
            self.play_song(0)
        else:
            self.stop()

    def previous(self):
        if not self.playlist: return
        if self.audio.position() > 3:
            self.audio.seek(0)
        else:
            self.play_song((self.index - 1) % len(self.playlist))

    def change_mode(self, spinner, text):
        mapping = {fa(x): x for x in ["عادی", "تکرار همه", "تکرار یک آهنگ", "پخش تکی", "تصادفی"]}
        self.mode = mapping.get(text, text)
        self.status("حالت پخش: " + self.mode)

    def change_volume(self, slider, value):
        self.audio.set_volume(value)

    def seek_start(self, slider, touch):
        if slider.collide_point(*touch.pos):
            self.seeking = True

    def seek_end(self, slider, touch):
        if slider.collide_point(*touch.pos) and self.seeking and self.duration > 0:
            self.audio.seek(slider.value / 100.0 * self.duration)
        self.seeking = False

    def search_song(self):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        field = TextInput(hint_text=fa("نام آهنگ"), multiline=False, size_hint_y=None, height=dp(48))
        box.add_widget(field)
        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        popup = Popup(title=fa("جستجوی آهنگ"), content=box, size_hint=(0.88, 0.32))
        def find():
            q = field.text.casefold().strip()
            for i, path in enumerate(self.playlist):
                if q and q in os.path.basename(path).casefold():
                    popup.dismiss()
                    self.play_song(i)
                    return
            self.status("آهنگ پیدا نشد")
            popup.dismiss()
        actions.add_widget(self.btn("جستجو", find))
        actions.add_widget(self.btn("انصراف", popup.dismiss))
        box.add_widget(actions)
        popup.open()

    def fmt(self, seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60:02}:{seconds % 60:02}"

    def update_player(self, _dt):
        if self.audio.player and not self.paused:
            pos = self.audio.position()
            if self.duration:
                if not self.seeking:
                    self.progress.value = pos / self.duration * 100
                self.time_label.text = f"{self.fmt(pos)} / {self.fmt(self.duration)}"
                if not self.audio.is_playing() and pos >= max(0, self.duration - 1.0):
                    if self.mode == "تکرار یک آهنگ":
                        self.play_song(self.index)
                    elif self.mode == "پخش تکی":
                        self.stop()
                    else:
                        self.next_track()

    def on_stop(self):
        self.audio.stop()

if __name__ == "__main__":
    NeonMusicApp().run()
