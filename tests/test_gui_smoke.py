"""Exercise KaBee's Tk windows and behavior using an isolated save directory."""
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import simpledialog
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_pet as appmod


class HiddenToplevel(tk.Toplevel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()

    def deiconify(self):
        pass


with tempfile.TemporaryDirectory() as directory:
    data = Path(directory)
    with patch.multiple(appmod, SAVE_PATH=data / 'kabee_save.json', SETTINGS_PATH=data / 'pet_settings.json'):
        root = tk.Tk()
        root.withdraw()
        errors = []
        root.report_callback_exception = lambda *error: errors.append(error)
        if sys.platform != 'win32':
            wm_attributes = root.wm_attributes
            root.wm_attributes = lambda *args: None if args[0] == '-transparentcolor' else wm_attributes(*args)
        try:
            with patch.object(simpledialog, 'askstring', return_value='KaBee Test'), patch.object(tk, 'Toplevel', HiddenToplevel):
                pet = appmod.DesktopPet(root)
                root.update()
                pet.show_settings()
                assert pet.settings.winfo_exists()
                assert (pet.settings_fullness_bar.value, pet.settings_mood_bar.value) == (50, 50)
                pet.hide_settings()
                pet.show_context_menu(SimpleNamespace(x_root=80, y_root=80))
                assert pet.context_popup.winfo_exists()
                pet.close_context_popup()

                for food, expected_fullness, expected_mood in [
                    ('cookie', 60, 58), ('milk', 85, 64), ('strawberry', 95, 69),
                ]:
                    assert pet.feed(food)
                    for callback in root.tk.splitlist(root.tk.call('after', 'info')):
                        root.after_cancel(callback)
                    for _ in range(250):
                        pet.animate()
                        for callback in root.tk.splitlist(root.tk.call('after', 'info')):
                            root.after_cancel(callback)
                        if pet.mode == 'idle' and not pet.heart_effect_items:
                            break
                    assert pet.mode == 'idle' and not pet.is_feeding
                    assert (pet.fullness, pet.mood) == (expected_fullness, expected_mood)

                assert pet.start_sleep(manual=True) and pet.sleep_stage == 'light'
                for current, following in [('light', 'sleep'), ('sleep', 'deep')]:
                    pet.sleep_stage_elapsed_ms = appmod.SLEEP_STAGE_DURATION_MS[current] - appmod.FRAME_MS
                    pet.update_sleep_animation()
                    assert pet.sleep_stage == following
                assert pet.wake_up() and not pet.is_sleeping
                pet.fullness = 10
                pet.update_auto_sleep()
                assert pet.standby_type == 'hungry'
                assert not errors, errors
                saved = appmod.load_persistent_data()
                assert saved['pet_name'] == 'KaBee Test' and saved['intimacy'] == 30
        finally:
            root.destroy()

print('Tk smoke test PASSED: initialization, menus, food animations, sleep, hungry idle and save data.')
