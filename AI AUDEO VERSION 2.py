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
        """Configures the dark theme for all application widgets."""
        BG_COLOR = "#2b2b2b"
        FG_COLOR = "#d9d9d9"
        ACCENT_COLOR = "#007acc"
        FRAME_BG = "#3c3c3c"
        BUTTON_BG = "#555555"
        BUTTON_FG = "#ffffff"
        
        self.root.configure(bg=BG_COLOR)
        self.style = ttk.Style(self.root)
        self.style.theme_use('clam')

        self.style.configure('.', background=BG_COLOR, foreground=FG_COLOR, font=('Segoe UI', 10))
        self.style.configure('TFrame', background=BG_COLOR)
        self.style.configure('TLabel', background=BG_COLOR, foreground=FG_COLOR)
        self.style.configure('TLabelframe', background=BG_COLOR, bordercolor="#777777")
        self.style.configure('TLabelframe.Label', background=BG_COLOR, foreground=FG_COLOR, font=('Segoe UI', 11, 'bold'))
        
        self.style.configure('TButton', background=BUTTON_BG, foreground=BUTTON_FG, borderwidth=1, padding=8, relief='raised')
        self.style.map('TButton', background=[('active', '#6a6a6a')])
        
        self.style.configure('Accent.TButton', background=ACCENT_COLOR, foreground=BUTTON_FG, font=('Segoe UI', 11, 'bold'))
        self.style.map('Accent.TButton', background=[('active', '#005f9e')])
        
        self.style.configure('TPanedwindow', background=BG_COLOR)
        self.style.configure('Horizontal.TProgressbar', troughcolor=FRAME_BG, background=ACCENT_COLOR, bordercolor=FRAME_BG)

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
        """Creates the two-pane layout and all child widgets."""
        # --- Main Layout ---
        paned_window = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned_window.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- Left Control Pane ---
        left_pane = ttk.Frame(paned_window, width=300, padding=10)
        paned_window.add(left_pane, weight=1)

        # -- Setup Frame --
        setup_frame = ttk.LabelFrame(left_pane, text="Configuration", padding="10")
        setup_frame.pack(fill=tk.X, expand=False, pady=(0, 15))
        setup_frame.columnconfigure(1, weight=1)
        ttk.Button(setup_frame, text="📁 Select Model", command=self.select_model).grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.model_label = ttk.Label(setup_frame, text="No model selected", relief="groove", padding=5)
        self.model_label.grid(row=0, column=1, sticky="ew")
        ttk.Button(setup_frame, text="🎤 Select Audio", command=self.select_audio).grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(10, 0))
        self.file_label = ttk.Label(setup_frame, text="No file selected", relief="groove", padding=5)
        self.file_label.grid(row=1, column=1, sticky="ew", pady=(10, 0))

        # -- Audio Info Frame --
        self.info_frame = ttk.LabelFrame(left_pane, text="Audio Info", padding="10")
        self.info_frame.pack(fill=tk.X, expand=False, pady=(0, 15))
        self.info_frame.columnconfigure(1, weight=1)
        ttk.Label(self.info_frame, text="Duration:").grid(row=0, column=0, sticky="w")
        self.duration_label = ttk.Label(self.info_frame, text="N/A")
        self.duration_label.grid(row=0, column=1, sticky="w")
        ttk.Label(self.info_frame, text="Channels:").grid(row=1, column=0, sticky="w")
        self.channels_label = ttk.Label(self.info_frame, text="N/A")
        self.channels_label.grid(row=1, column=1, sticky="w")
        self.info_frame.pack_forget() # Hide until file is loaded

        # -- Control Button --
        self.convert_button = ttk.Button(left_pane, text="▶ START TRANSCRIPTION", style="Accent.TButton", command=self.start_transcription_thread)
        self.convert_button.pack(fill=tk.X, expand=False, ipady=5, pady=(0, 15))
        
        # -- Actions Frame --
        actions_frame = ttk.LabelFrame(left_pane, text="Actions", padding="10")
        actions_frame.pack(fill=tk.X, expand=False)
        actions_frame.columnconfigure((0, 1), weight=1)
        ttk.Button(actions_frame, text="📋 Copy Text", command=self.copy_to_clipboard).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        ttk.Button(actions_frame, text="🗑️ Clear All", command=self.clear_all).grid(row=0, column=1, sticky="ew", padx=(5, 0))

        # --- Right Text Pane ---
        right_pane = ttk.Frame(paned_window)
        paned_window.add(right_pane, weight=3)
        right_pane.rowconfigure(0, weight=1)
        right_pane.columnconfigure(0, weight=1)
        
        self.text_area = scrolledtext.ScrolledText(
            right_pane, wrap=tk.WORD, font=("Consolas", 11), relief="flat",
            bg="#252526", fg="#d4d4d4", insertbackground="#d4d4d4"
        )
        self.text_area.grid(row=0, column=0, sticky="nsew")

        # --- Status Bar ---
        status_frame = ttk.Frame(self.root, padding=(5, 2), relief="solid", borderwidth=1)
        status_frame.pack(side=tk.BOTTOM, fill=tk.X, expand=False)
        self.status_label = ttk.Label(status_frame, text="Ready")
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_bar = ttk.Progressbar(status_frame, orient='horizontal', mode='determinate', style='Horizontal.TProgressbar')
        self.progress_bar.pack(side=tk.RIGHT)

    def start_transcription_thread(self):
        # ... (Same as previous version)
        if not self.file_path or not self.model_path:
            messagebox.showwarning("Missing Inputs", "Please select both a model and an audio file.")
            return
        
        self.convert_button.config(state=tk.DISABLED, text="⌛ TRANSCRIBING...")
        self.text_area.delete(1.0, tk.END)
        thread = threading.Thread(target=self.run_transcription, daemon=True)
        thread.start()

    def run_transcription(self):
        # ... (Simplified to remove timestamp logic)
        try:
            self._update_status("Preparing audio file...")
            wav_path = self._prepare_wav()
            if not wav_path: return

            self._update_status("Loading model and starting transcription...")
            model = Model(self.model_path)
            with wave.open(wav_path, "rb") as wf:
                rec = KaldiRecognizer(model, wf.getframerate())
                rec.SetWords(True)
                total_frames = wf.getnframes()
                results = []
                
                while True:
                    data = wf.readframes(4000)
                    if len(data) == 0: break
                    
                    self._update_progress((wf.tell() / total_frames) * 100)
                    if rec.AcceptWaveform(data):
                        res = json.loads(rec.Result())
                        if 'result' in res: results.extend(res['result'])
                    else:
                        partial = json.loads(rec.PartialResult())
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
        # ... (Same as previous version)
        text = ' '.join([res['word'] for res in result_list])
        text = text.strip()
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'([.?!])\s*', r'\1\n\n', text)
        return '\n'.join([s.strip().capitalize() for s in text.split('\n') if s.strip()])
    
    def _prepare_wav(self):
        # ... (Same as previous version)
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
        # ... (Updated to show info panel)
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
        # ... (Updated to hide info panel)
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
    # These methods are identical to the previous version and are included for completeness.
    def select_model(self, *args):
        path = filedialog.askdirectory(title="Select Vosk Model Folder")
        if path and os.path.exists(os.path.join(path, "am")) and os.path.exists(os.path.join(path, "conf")):
            self.model_path = path
            self.model_label.config(text=f".../{os.path.basename(path)}")
            self._update_status("Model selected. Select an audio file.")
        elif path: messagebox.showerror("Invalid Model", "The selected folder does not appear to be a valid Vosk model.")

    def save_as_txt(self): self._save_file(".txt", "Text Document", lambda p: p.write_text(self.transcript_text, encoding='utf-8'))
    def save_as_docx(self): self._save_file(".docx", "Word Document", self._save_docx_logic)
    def _save_docx_logic(self, file_path):
        doc = Document(); doc.add_heading("Audio Transcription", level=1); doc.add_paragraph(self.transcript_text); doc.save(file_path)
        
    def _save_file(self, extension, file_type, save_function):
        if not self.transcript_text.strip(): messagebox.showwarning("No Content", "There is nothing to save."); return
        file_path = filedialog.asksaveasfilename(defaultextension=extension, filetypes=[(file_type, f"*{extension}")])
        if file_path:
            try: save_function(file_path); messagebox.showinfo("Success", "File saved successfully."); self._update_status("File saved.")
            except Exception as e: self._show_error("Save Error", f"Failed to save file: {e}")
    
    def copy_to_clipboard(self):
        if not self.transcript_text.strip(): return
        self.root.clipboard_clear(); self.root.clipboard_append(self.transcript_text); self._update_status("Text copied to clipboard!")

    def _update_status(self, text): self.root.after(0, lambda: self.status_label.config(text=text))
    def _update_progress(self, value): self.root.after(0, lambda: self.progress_bar.config(value=min(value, 100)))
    def _update_text_area(self, text): self.root.after(0, lambda: self.text_area.insert(tk.END, text))
    def _show_error(self, title, message): self.root.after(0, lambda: messagebox.showerror(title, message))
    def _cleanup(self):
        self.root.after(0, lambda: self.convert_button.config(state=tk.NORMAL, text="▶ START TRANSCRIPTION"))
        self._update_progress(0)
        if self.temp_wav_path and os.path.exists(self.temp_wav_path):
            try: os.remove(self.temp_wav_path); self.temp_wav_path = ""
            except OSError: pass

# --- Main execution block ---
if __name__ == "__main__":
    root = tk.Tk()
    app = AdvancedTranscriberApp(root)
    root.mainloop()