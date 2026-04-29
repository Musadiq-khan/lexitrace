"""
╔══════════════════════════════════════════════════════════════╗
║           Desktop Translator — Production Build              ║
║                                                              ║
║  Stack: customtkinter · googletrans · pytesseract · pyttsx3  ║
║                                                              ║
║  WINDOWS SETUP                                               ║
║  1. Install Tesseract OCR and note the install directory.    ║
║  2. Open  ocr_engine.py  and set the path:                   ║
║       pytesseract.pytesseract.tesseract_cmd =                ║
║           r"D:\full stack dev\tesseract\tesseract.exe"       ║
║  3. pip install customtkinter googletrans==3.1.0a0           ║
║           pytesseract Pillow pyttsx3                         ║
║  4. python translator_app.py                                 ║
╚══════════════════════════════════════════════════════════════╝
"""

# ── Standard library ────────────────────────────────────────
import sys
import os
import threading
import socket

# Fix Windows console encoding — EasyOCR progress bars use Unicode
# characters (█) that the default cp1252 codec cannot handle.
os.environ["PYTHONIOENCODING"] = "utf-8"
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── Third-party ─────────────────────────────────────────────
import customtkinter as ctk
from tkinter import filedialog, messagebox
from googletrans import Translator, LANGUAGES
import pyttsx3

# ── Local modules ───────────────────────────────────────────
from database import initialize_db, save_translation, fetch_all_translations, delete_all_translations
from ocr_engine import extract_text_from_image, get_available_ocr_languages

# ── Appearance ──────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ── Language map (display → code) ───────────────────────────
LANG_MAP = {name.title(): code for code, name in LANGUAGES.items()}
LANG_LIST = sorted(LANG_MAP.keys())


# ═════════════════════════════════════════════════════════════
#  Helpers
# ═════════════════════════════════════════════════════════════

def check_internet(host="8.8.8.8", port=53, timeout=3) -> bool:
    """Quick DNS-port check to verify network connectivity."""
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except OSError:
        return False


# ═════════════════════════════════════════════════════════════
#  Main Application
# ═════════════════════════════════════════════════════════════

class TranslatorApp(ctk.CTk):
    """Main window for the Desktop Translator."""

    WIDTH = 900
    HEIGHT = 680

    def __init__(self):
        super().__init__()
        self.title("Desktop Translator")
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.minsize(800, 600)
        self.resizable(True, True)

        # Translator client (re-used across calls)
        self.translator = Translator()
        self.tts_engine = pyttsx3.init()

        # Initialise database
        initialize_db()

        # Build UI
        self._build_ui()

    # ─────────────────────────────────────────────────────────
    #  UI Construction
    # ─────────────────────────────────────────────────────────

    def _build_ui(self):
        """Assemble all widgets."""

        # ── Header ──────────────────────────────────────────
        header = ctk.CTkLabel(
            self,
            text="🌐  Desktop Translator",
            font=ctk.CTkFont(size=26, weight="bold"),
        )
        header.pack(pady=(18, 6))

        subtitle = ctk.CTkLabel(
            self,
            text="Translate text or extract from images — powered by Google Translate",
            font=ctk.CTkFont(size=13),
            text_color="gray",
        )
        subtitle.pack(pady=(0, 12))

        # ── Tab view ────────────────────────────────────────
        self.tabs = ctk.CTkTabview(self, width=860, height=560)
        self.tabs.pack(padx=20, pady=(0, 20), fill="both", expand=True)

        self.tab_translate = self.tabs.add("Translate")
        self.tab_history = self.tabs.add("History")

        self._build_translate_tab()
        self._build_history_tab()

    # ── Translate tab ───────────────────────────────────────

    def _build_translate_tab(self):
        tab = self.tab_translate

        # -- Input section --
        input_frame = ctk.CTkFrame(tab, fg_color="transparent")
        input_frame.pack(fill="x", padx=10, pady=(10, 5))

        ctk.CTkLabel(
            input_frame, text="Source Text", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w")

        self.input_box = ctk.CTkTextbox(tab, height=130, font=ctk.CTkFont(size=14))
        self.input_box.pack(fill="x", padx=10, pady=(0, 8))

        # -- OCR controls row --
        ocr_row = ctk.CTkFrame(tab, fg_color="transparent")
        ocr_row.pack(fill="x", padx=10, pady=4)

        self.btn_ocr = ctk.CTkButton(
            ocr_row, text="📷  Image-to-Text", width=160, command=self._ocr_action
        )
        self.btn_ocr.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(ocr_row, text="OCR Language:", font=ctk.CTkFont(size=13)).pack(
            side="left", padx=(4, 6)
        )

        self.ocr_lang_var = ctk.StringVar(value="Auto-Detect")
        self.ocr_lang_combo = ctk.CTkComboBox(
            ocr_row,
            values=get_available_ocr_languages(),
            variable=self.ocr_lang_var,
            width=190,
        )
        self.ocr_lang_combo.pack(side="left")

        # -- Translation controls row --
        ctrl = ctk.CTkFrame(tab, fg_color="transparent")
        ctrl.pack(fill="x", padx=10, pady=4)

        ctk.CTkLabel(ctrl, text="Target Language:", font=ctk.CTkFont(size=13)).pack(
            side="left", padx=(0, 6)
        )

        self.lang_var = ctk.StringVar(value="English")
        self.lang_combo = ctk.CTkComboBox(
            ctrl, values=LANG_LIST, variable=self.lang_var, width=200
        )
        self.lang_combo.pack(side="left")

        self.btn_translate = ctk.CTkButton(
            ctrl,
            text="🔄  Translate",
            width=140,
            fg_color="#1f6aa5",
            hover_color="#144870",
            command=self._translate_action,
        )
        self.btn_translate.pack(side="right")

        self.btn_speak = ctk.CTkButton(
            ctrl,
            text="🔊  Speak",
            width=100,
            fg_color="#2a7a2a",
            hover_color="#1a5a1a",
            command=self._speak_action,
        )
        self.btn_speak.pack(side="right", padx=(0, 10))

        # -- Output section --
        out_frame = ctk.CTkFrame(tab, fg_color="transparent")
        out_frame.pack(fill="x", padx=10, pady=(12, 2))

        self.detected_label = ctk.CTkLabel(
            out_frame,
            text="Detected: —",
            font=ctk.CTkFont(size=12),
            text_color="gray",
        )
        self.detected_label.pack(side="left")

        ctk.CTkLabel(
            out_frame, text="Translated Text", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w")

        self.output_box = ctk.CTkTextbox(tab, height=130, font=ctk.CTkFont(size=14))
        self.output_box.pack(fill="x", padx=10, pady=(0, 8))

        # -- Status bar --
        self.status_label = ctk.CTkLabel(
            tab, text="Ready", font=ctk.CTkFont(size=12), text_color="#4a9eff"
        )
        self.status_label.pack(anchor="w", padx=14, pady=(0, 4))

    # ── History tab ─────────────────────────────────────────

    def _build_history_tab(self):
        tab = self.tab_history

        top_bar = ctk.CTkFrame(tab, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(10, 8))

        ctk.CTkLabel(
            top_bar,
            text="Translation History",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(side="left")

        self.btn_refresh = ctk.CTkButton(
            top_bar, text="🔃  Refresh", width=110, command=self._load_history
        )
        self.btn_refresh.pack(side="right", padx=(10, 0))

        self.btn_delete_all = ctk.CTkButton(
            top_bar,
            text="🗑️  Delete All",
            width=120,
            fg_color="#b02a2a",
            hover_color="#8a1f1f",
            command=self._delete_all_action,
        )
        self.btn_delete_all.pack(side="right")

        # Scrollable container for history cards
        self.history_scroll = ctk.CTkScrollableFrame(tab)
        self.history_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._load_history()

    # ─────────────────────────────────────────────────────────
    #  Actions
    # ─────────────────────────────────────────────────────────

    def _set_status(self, text: str, color: str = "#4a9eff"):
        self.status_label.configure(text=text, text_color=color)

    def _ocr_action(self):
        """Open file dialog → run OCR in a background thread."""
        filetypes = [("Image Files", "*.png *.jpg *.jpeg *.bmp *.tiff *.webp")]
        path = filedialog.askopenfilename(title="Select Image", filetypes=filetypes)
        if not path:
            return

        ocr_lang = self.ocr_lang_var.get()
        self.btn_ocr.configure(state="disabled")
        self._set_status(f"⏳ Extracting text with EasyOCR ({ocr_lang})… please wait")

        threading.Thread(
            target=self._do_ocr,
            args=(path, ocr_lang),
            daemon=True,
        ).start()

    def _do_ocr(self, path: str, ocr_lang: str):
        """Background worker for OCR extraction."""
        try:
            text = extract_text_from_image(path, ocr_lang=ocr_lang)

            def _update():
                self.btn_ocr.configure(state="normal")
                if not text:
                    messagebox.showwarning("OCR Result", "No text could be extracted from the image.")
                    self._set_status("OCR returned empty result.", "#ffaa00")
                    return
                self.input_box.delete("1.0", "end")
                self.input_box.insert("1.0", text)
                self._set_status("✅ Text extracted successfully.")

            self.after(0, _update)
        except Exception as exc:
            self.after(0, lambda: messagebox.showerror("OCR Error", str(exc)))
            self.after(0, lambda: self._set_status("❌ OCR failed.", "#ff4444"))
            self.after(0, lambda: self.btn_ocr.configure(state="normal"))

    def _translate_action(self):
        """Run translation in a background thread."""
        source_text = self.input_box.get("1.0", "end").strip()
        if not source_text:
            messagebox.showinfo("Empty Input", "Please enter or extract some text first.")
            return

        target_name = self.lang_var.get()
        target_code = LANG_MAP.get(target_name)
        if not target_code:
            messagebox.showwarning("Language", "Please select a valid target language.")
            return

        self.btn_translate.configure(state="disabled")
        self._set_status("⏳ Translating…")

        threading.Thread(
            target=self._do_translate,
            args=(source_text, target_code, target_name),
            daemon=True,
        ).start()

    def _do_translate(self, text: str, target_code: str, target_name: str):
        """Background worker for translation + DB save."""
        try:
            if not check_internet():
                self.after(0, lambda: messagebox.showerror(
                    "No Internet",
                    "Cannot reach the translation service.\n"
                    "Please check your internet connection and try again.",
                ))
                self.after(0, lambda: self._set_status("❌ No internet connection.", "#ff4444"))
                self.after(0, lambda: self.btn_translate.configure(state="normal"))
                return

            result = self.translator.translate(text, dest=target_code)

            src_lang = LANGUAGES.get(result.src, result.src).title()
            translated = result.text

            # Update UI on the main thread
            def _update():
                self.output_box.delete("1.0", "end")
                self.output_box.insert("1.0", translated)
                self.detected_label.configure(text=f"Detected: {src_lang}")
                self._set_status(f"✅ Translated from {src_lang} → {target_name}")
                self.btn_translate.configure(state="normal")

            self.after(0, _update)

            # Persist to database
            save_translation(text, translated, src_lang, target_name)

        except Exception as exc:
            self.after(0, lambda: messagebox.showerror("Translation Error", str(exc)))
            self.after(0, lambda: self._set_status("❌ Translation failed.", "#ff4444"))
            self.after(0, lambda: self.btn_translate.configure(state="normal"))

    def _speak_action(self):
        """Read the translated text aloud in a background thread."""
        text = self.output_box.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Nothing to Speak", "Translate something first.")
            return
        threading.Thread(target=self._do_speak, args=(text,), daemon=True).start()

    def _do_speak(self, text: str):
        """Background worker for TTS playback."""
        try:
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as exc:
            self.after(0, lambda: messagebox.showerror("Audio Error", str(exc)))

    # ── History helpers ─────────────────────────────────────

    def _load_history(self):
        """Refresh the scrollable history list."""
        # Clear existing cards
        for widget in self.history_scroll.winfo_children():
            widget.destroy()

        rows = fetch_all_translations()

        if not rows:
            ctk.CTkLabel(
                self.history_scroll,
                text="No translations yet.",
                font=ctk.CTkFont(size=14),
                text_color="gray",
            ).pack(pady=40)
            return

        for row in rows:
            self._create_history_card(row)

    def _create_history_card(self, row):
        """Build a single history entry card."""
        card = ctk.CTkFrame(self.history_scroll, corner_radius=10)
        card.pack(fill="x", pady=5, padx=4)

        # Top row: languages + timestamp
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(8, 2))

        lang_label = ctk.CTkLabel(
            top,
            text=f"{row['source_lang']}  →  {row['target_lang']}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#4a9eff",
        )
        lang_label.pack(side="left")

        ts_label = ctk.CTkLabel(
            top,
            text=row["timestamp"],
            font=ctk.CTkFont(size=11),
            text_color="gray",
        )
        ts_label.pack(side="right")

        # Original text (truncated)
        orig = row["original_text"]
        orig_display = (orig[:120] + "…") if len(orig) > 120 else orig
        ctk.CTkLabel(
            card,
            text=f"Original:  {orig_display}",
            font=ctk.CTkFont(size=12),
            anchor="w",
            wraplength=780,
        ).pack(fill="x", padx=12, pady=(2, 1))

        # Translated text (truncated)
        trans = row["translated_text"]
        trans_display = (trans[:120] + "…") if len(trans) > 120 else trans
        ctk.CTkLabel(
            card,
            text=f"Translated:  {trans_display}",
            font=ctk.CTkFont(size=12),
            anchor="w",
            wraplength=780,
            text_color="#7fdb7f",
        ).pack(fill="x", padx=12, pady=(1, 8))

    def _delete_all_action(self):
        """Confirm and wipe the entire history."""
        if messagebox.askyesno("Confirm Delete", "Delete ALL translation history?"):
            delete_all_translations()
            self._load_history()


# ═════════════════════════════════════════════════════════════
#  Entry Point
# ═════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = TranslatorApp()
    app.mainloop()
