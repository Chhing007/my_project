import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import wave
import json
import threading
import os
import re

# --- Please install required libraries first ---
# pip install vosk pydub python-docx
from vosk import Model, KaldiRecognizer
from pydub import AudioSegment
from docx import Document

class AdvancedTranscriberApp:
    """
    A redesigned offline audio transcription app with a two-pane UI,
    menu bar, audio file inspector, and a polished dark theme.
    """
    def __init__(self, root):
        self.root = root
        self.root.title("Advanced Offline Audio Transcriber")
        self.root.geometry("1000x700")
        self.root.minsize(800, 600)

        # --- Instance variables ---
        self.file_path = ""
        self.model_path = ""
        self.transcript_text = ""
        self.temp_wav_path = ""

        self._setup_styles()
        self._create_menu()
        self._create_widgets()
        self._update_status("Welcome! Please select a model and an audio file to begin.")

    def _setup_styles(self):
        """Modern Neo-Dark theme."""
        BG = "#1e1e1e"
        CARD = "#252526"
        BORDER = "#3a3a3a"
        TEXT = "#e5e5e5"
        ACCENT = "#4aa8ff"
        BTN = "#3b3b3b"
        BTN_ACTIVE = "#505050"

        self.root.configure(bg=BG)
        
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            # If 'clam' not available fallback to default
            pass

        # Global
        style.configure('.', background=BG, foreground=TEXT, font=('Segoe UI', 10))

        # Frames
        style.configure('TFrame', background=BG)
        style.configure('TLabelframe', background=BG, relief="groove", bordercolor=BORDER)
        style.configure('TLabelframe.Label', background=BG, foreground=TEXT, font=('Segoe UI', 11, 'bold'))

        # Buttons
        style.configure('TButton',
                        background=BTN,
                        foreground=TEXT,
                        padding=8,
                        relief="flat",
                        borderwidth=0)

        style.map('TButton',
                  background=[('active', BTN_ACTIVE)],
                  relief=[('pressed', 'sunken')])

        # Accent Button
        style.configure('Accent.TButton',
                        background=ACCENT,
                        foreground="#ffffff",
                        font=('Segoe UI', 11, 'bold'),
                        padding=10,
                        borderwidth=0)

        style.map('Accent.TButton',
                  background=[('active', '#2f95e5')])

        # Progressbar
        style.configure("Horizontal.TProgressbar",
                        background=ACCENT,
                        troughcolor=CARD,
                        bordercolor=CARD)

        self.style = style

    def _create_menu(self):
        """Creates the main application menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # File Menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open Audio File...", command=self.select_audio)
        file_menu.add_command(label="Select Model...", command=self.select_model)
        file_menu.add_separator()
        save_menu = tk.Menu(file_menu, tearoff=0)
        file_menu.add_cascade(label="Save Transcript As...", menu=save_menu)
        save_menu.add_command(label="Text File (.txt)", command=self.save_as_txt)
        save_menu.add_command(label="Word Document (.docx)", command=self.save_as_docx)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)

        # Help Menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About...", command=self._show_about_dialog)

    def _create_widgets(self):
        # Root Paned Window
        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Left Panel (Control)
        left = ttk.Frame(paned, width=320)
        paned.add(left, weight=1)

        # RIGHT — Transcript panel
        right = ttk.Frame(paned)
        paned.add(right, weight=3)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)

        # -------------------------------
        # LEFT PANEL CONTENT
        # -------------------------------

        # CONFIGURATION CARD
        config = ttk.LabelFrame(left, text="Setup", padding=12)
        config.pack(fill=tk.X, pady=(0,15))
        config.columnconfigure(1, weight=1)

        ttk.Button(config, text="📁 Select Model", command=self.select_model).grid(row=0, column=0, sticky="ew", pady=6)
        self.model_label = ttk.Label(config, text="No model selected", relief="groove", padding=5)
        self.model_label.grid(row=0, column=1, sticky="ew", padx=8)

        ttk.Button(config, text="🎧 Select Audio", command=self.select_audio).grid(row=1, column=0, sticky="ew", pady=6)
        self.file_label = ttk.Label(config, text="No file selected", relief="groove", padding=5)
        self.file_label.grid(row=1, column=1, sticky="ew", padx=8)

        # AUDIO INFO CARD
        self.info_frame = ttk.LabelFrame(left, text="Audio Info", padding=12)
        self.info_frame.pack(fill=tk.X, pady=(0,15))
        self.info_frame.columnconfigure(1, weight=1)
        self.info_frame.pack_forget()

        ttk.Label(self.info_frame, text="Duration:").grid(row=0, column=0, sticky="w")
        self.duration_label = ttk.Label(self.info_frame, text="N/A")
        self.duration_label.grid(row=0, column=1, sticky="w")

        ttk.Label(self.info_frame, text="Channels:").grid(row=1, column=0, sticky="w")
        self.channels_label = ttk.Label(self.info_frame, text="N/A")
        self.channels_label.grid(row=1, column=1, sticky="w")

        # START BUTTON
        self.convert_button = ttk.Button(left, 
                                         text="▶ START TRANSCRIPTION",
                                         style="Accent.TButton",
                                         command=self.start_transcription_thread)
        self.convert_button.pack(fill=tk.X, pady=(0,15))

        # ACTIONS CARD
        actions = ttk.LabelFrame(left, text="Tools", padding=12)
        actions.pack(fill=tk.X)

        ttk.Button(actions, text="📋 Copy Text", command=self.copy_to_clipboard).pack(fill=tk.X, pady=6)
        ttk.Button(actions, text="🗑️ Clear All", command=self.clear_all).pack(fill=tk.X, pady=6)

        # -------------------------------
        # RIGHT — TEXT OUTPUT
        # -------------------------------

        self.text_area = scrolledtext.ScrolledText(
            right,
            wrap=tk.WORD,
            font=("Consolas", 11),
            relief="flat",
            bg="#141414",
            fg="#dcdcdc",
            insertbackground="#ffffff",
            padx=12,
            pady=12
        )
        self.text_area.grid(row=0, column=0, sticky="nsew")

        # STATUS BAR
        status = ttk.Frame(self.root, padding=5)
        status.pack(side=tk.BOTTOM, fill=tk.X)
        self.status_label = ttk.Label(status, text="Ready")
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_bar = ttk.Progressbar(status, mode='determinate', style='Horizontal.TProgressbar')
        self.progress_bar.pack(side=tk.RIGHT, padx=6, ipadx=50)

    def start_transcription_thread(self):
        if not self.file_path or not self.model_path:
            messagebox.showwarning("Missing Inputs", "Please select both a model and an audio file.")
            return
        
        self.convert_button.config(state=tk.DISABLED, text="⌛ TRANSCRIBING...")
        self.text_area.delete(1.0, tk.END)
        thread = threading.Thread(target=self.run_transcription, daemon=True)
        thread.start()

    def run_transcription(self):
        try:
            self._update_status("Preparing audio file...")
            wav_path = self._prepare_wav()
            if not wav_path:
                self._update_status("⚠️ Audio preparation failed.")
                self.root.after(0, lambda: self.convert_button.config(state=tk.NORMAL, text="▶ START TRANSCRIPTION"))
                return

            self._update_status("Loading model and starting transcription...")
            model = Model(self.model_path)
            with wave.open(wav_path, "rb") as wf:
                rec = KaldiRecognizer(model, wf.getframerate())
                rec.SetWords(True)
                total_frames = wf.getnframes()
                results = []
                
                while True:
                    data = wf.readframes(4000)
                    if len(data) == 0:
                        break
                    
                    self._update_progress((wf.tell() / total_frames) * 100)
                    if rec.AcceptWaveform(data):
                        res = json.loads(rec.Result())
                        if 'result' in res: results.extend(res['result'])
                    else:
                        partial = json.loads(rec.PartialResult())
                        if 'partial' in partial:
                            self._update_status(f"Live: {partial['partial']}")

                final_res = json.loads(rec.FinalResult())
                if 'result' in final_res: results.extend(final_res['result'])

            self.transcript_text = self._format_plain_text(results)
            self._update_text_area(self.transcript_text or "❌ No speech was detected.")
            self._update_status("✅ Transcription complete!")
        except Exception as e:
            self._show_error("Transcription Error", f"An error occurred: {e}")
            self._update_status("⚠️ Error during transcription.")
        finally:
            self._cleanup()
            
    def _format_plain_text(self, result_list):
        text = ' '.join([res.get('word', '') for res in result_list])
        text = text.strip()
        text = re.sub(r'\s+', ' ', text)
        # Insert paragraph breaks after sentence enders for readability
        text = re.sub(r'([.?!])\s*', r'\1\n\n', text)
        return '\n'.join([s.strip().capitalize() for s in text.split('\n') if s.strip()])
    
    def _prepare_wav(self):
        try:
            audio = AudioSegment.from_file(self.file_path)
            audio = audio.set_channels(1).set_frame_rate(16000)
            self.temp_wav_path = os.path.join(os.path.dirname(self.file_path), "temp_transcription_audio.wav")
            audio.export(self.temp_wav_path, format="wav")
            return self.temp_wav_path
        except Exception as e:
            self._show_error("Audio Conversion Error", f"Could not process audio file: {e}")
            return None
            
    def select_audio(self):
        path = filedialog.askopenfilename(filetypes=[("Audio Files", "*.wav *.mp3 *.flac *.m4a"), ("All files", "*.*")])
        if path:
            self.file_path = path
            self.file_label.config(text=os.path.basename(path))
            self.text_area.delete(1.0, tk.END)
            self._update_audio_info(path)
            self._update_status("Audio selected. Ready to transcribe.")

    def _update_audio_info(self, path):
        """Extracts and displays audio properties in the UI."""
        try:
            audio = AudioSegment.from_file(path)
            duration_sec = len(audio) / 1000.0
            self.duration_label.config(text=f"{duration_sec:.2f} seconds")
            channels = "Stereo" if audio.channels == 2 else "Mono"
            self.channels_label.config(text=f"{channels} ({audio.channels})")
            self.info_frame.pack(fill=tk.X, expand=False, pady=(0, 15)) # Show the frame
        except Exception as e:
            self.duration_label.config(text="Error")
            self.channels_label.config(text="Error")
            print(f"Could not get audio info: {e}")

    def clear_all(self):
        self.file_path = ""
        self.transcript_text = ""
        self.text_area.delete(1.0, tk.END)
        self.file_label.config(text="No file selected")
        self.info_frame.pack_forget()
        self._update_status("Ready")
        self._update_progress(0)

    def _show_about_dialog(self):
        """Displays the about messagebox."""
        messagebox.showinfo(
            "About Advanced Audio Transcriber",
            "Version: 3.0\n\n"
            "An offline tool to convert speech to text using the Vosk engine.\n\n"
            "Created with Python and Tkinter."
        )

    # --- Other methods (select_model, save_as_txt, save_as_docx, copy_to_clipboard, thread-safe updates, cleanup) ---
    def select_model(self, *args):
        path = filedialog.askdirectory(title="Select Vosk Model Folder")
        if path:
            # Basic check - a Vosk model typically has 'am' and 'conf' directories/files but models vary.
            # We perform a light check: path exists.
            if os.path.exists(path):
                self.model_path = path
                self.model_label.config(text=f".../{os.path.basename(path)}")
                self._update_status("Model selected. Select an audio file.")
            else:
                messagebox.showerror("Invalid Model", "The selected folder does not appear to be a valid Vosk model.")

    def save_as_txt(self):
        if not self.transcript_text.strip():
            messagebox.showwarning("No Content", "There is nothing to save.")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text Document", "*.txt")])
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(self.transcript_text)
                messagebox.showinfo("Success", "File saved successfully.")
                self._update_status("File saved.")
            except Exception as e:
                self._show_error("Save Error", f"Failed to save file: {e}")

    def save_as_docx(self):
        if not self.transcript_text.strip():
            messagebox.showwarning("No Content", "There is nothing to save.")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".docx", filetypes=[("Word Document", "*.docx")])
        if file_path:
            try:
                self._save_docx_logic(file_path)
                messagebox.showinfo("Success", "File saved successfully.")
                self._update_status("File saved.")
            except Exception as e:
                self._show_error("Save Error", f"Failed to save file: {e}")

    def _save_docx_logic(self, file_path):
        doc = Document()
        doc.add_heading("Audio Transcription", level=1)
        # Break transcript into paragraphs for better docx formatting
        for paragraph in self.transcript_text.split("\n\n"):
            doc.add_paragraph(paragraph.strip())
        doc.save(file_path)
        
    def copy_to_clipboard(self):
        if not self.transcript_text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.transcript_text)
        self._update_status("Text copied to clipboard!")

    def _update_status(self, text):
        self.root.after(0, lambda: self.status_label.config(text=text))

    def _update_progress(self, value):
        # value should be 0..100
        safe_val = max(0.0, min(100.0, value))
        self.root.after(0, lambda: self.progress_bar.config(value=safe_val))

    def _update_text_area(self, text):
        # Insert text into the text widget (thread-safe via .after)
        def insert():
            self.text_area.delete(1.0, tk.END)
            self.text_area.insert(tk.END, text)
            # Keep internal transcript_text updated too
            self.transcript_text = text
        self.root.after(0, insert)

    def _show_error(self, title, message):
        self.root.after(0, lambda: messagebox.showerror(title, message))

    def _cleanup(self):
        self.root.after(0, lambda: self.convert_button.config(state=tk.NORMAL, text="▶ START TRANSCRIPTION"))
        self._update_progress(0)
        if self.temp_wav_path and os.path.exists(self.temp_wav_path):
            try:
                os.remove(self.temp_wav_path)
                self.temp_wav_path = ""
            except OSError:
                pass

# --- Main execution block ---
if __name__ == "__main__":
    root = tk.Tk()
    app = AdvancedTranscriberApp(root)
    root.mainloop()
