# YouTube Subtitle Downloader - Clean Script Format
# Install requirements: pip install PyQt6 yt-dlp

import sys
import os
import json
import threading
import re
import time
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QLineEdit, QPushButton, QCheckBox, QTextEdit, 
    QFrame, QFileDialog, QGroupBox, QScrollArea, QMessageBox, QComboBox
)
from PyQt6.QtCore import Qt, QRunnable, QThreadPool, QObject, pyqtSignal
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
import yt_dlp

DEFAULT_CONFIG = {
    "download_path": str(Path.home() / "Downloads" / "YouTubeScripts"),
    "subtitle_languages": ["en"],
    "auto_subtitles": False,
    "output_format": "script"
}

SUBTITLE_LANGS = ["en", "es", "fr", "de", "it", "pt", "ru", "ja", "ko", "zh", "ar", "hi"]
OUTPUT_FORMATS = ["script", "srt", "txt"]


class WorkerSignals(QObject):
    progress = pyqtSignal(dict)
    finished = pyqtSignal()
    error = pyqtSignal(str)
    log = pyqtSignal(str)


class DownloadWorker(QRunnable):
    def __init__(self, url, options, output_format="script", download_path=""):
        super().__init__()
        self.url = url
        self.options = options
        self.output_format = output_format
        self.download_path = download_path
        self.signals = WorkerSignals()
        self.is_running = True
        
    def progress_hook(self, d):
        if self.is_running:
            self.signals.progress.emit(d)
    
    def clean_webvtt_to_script(self, content):
        """Convert WebVTT to clean script format"""
        lines = content.split('\n')
        script_lines = []
        seen_texts = set()
        
        for line in lines:
            line = line.strip()
            
            # Skip WebVTT header and metadata
            if not line or line.startswith('WEBVTT') or line.startswith('Kind:') or line.startswith('Language:'):
                continue
            
            # Skip timestamp lines (00:00:00.000 --> 00:00:00.000)
            if re.match(r'^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->', line):
                continue
            
            # Skip position info (align:start position:0%)
            if 'align:' in line or 'position:' in line:
                continue
            
            # Clean up inline tags and timing codes
            # Remove <c> tags
            line = re.sub(r'<c[^>]*>', '', line)
            line = line.replace('</c>', '')
            # Remove timing codes like <00:00:00.320>
            line = re.sub(r'<\d{2}:\d{2}:\d{2}\.\d{3}>', '', line)
            # Remove other HTML-like tags
            line = re.sub(r'<[^>]+>', '', line)
            
            # Clean up whitespace
            line = ' '.join(line.split())
            
            if line:
                # Avoid duplicates
                if line not in seen_texts:
                    script_lines.append(line)
                    seen_texts.add(line)
        
        # Join with single spaces to create flowing text
        return ' '.join(script_lines)
    
    def clean_srt_to_script(self, content):
        """Convert SRT to clean script format"""
        lines = content.split('\n')
        script_lines = []
        seen_texts = set()
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Skip subtitle numbers
            if line.isdigit():
                continue
            
            # Skip timestamp lines
            if re.match(r'^\d{2}:\d{2}:\d{2}[,.]\d{3}\s+-->', line):
                continue
            
            # Remove HTML tags
            line = re.sub(r'<[^>]+>', '', line)
            
            # Clean up whitespace
            line = ' '.join(line.split())
            
            if line:
                # Avoid duplicates
                if line not in seen_texts:
                    script_lines.append(line)
                    seen_texts.add(line)
        
        return ' '.join(script_lines)
    
    def post_process_subtitle(self, filepath, output_format):
        """Post-process the downloaded subtitle file"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            if output_format == "script":
                # Detect format and convert to script
                if 'WEBVTT' in content[:100]:
                    cleaned = self.clean_webvtt_to_script(content)
                else:
                    cleaned = self.clean_srt_to_script(content)
                
                # Format as paragraphs (split into sentences and group)
                sentences = re.split(r'(?<=[.!?])\s+', cleaned)
                paragraphs = []
                current_para = []
                
                for sentence in sentences:
                    sentence = sentence.strip()
                    if sentence:
                        current_para.append(sentence)
                        # Create new paragraph every 3-5 sentences
                        if len(current_para) >= 4:
                            paragraphs.append(' '.join(current_para))
                            current_para = []
                
                if current_para:
                    paragraphs.append(' '.join(current_para))
                
                # Write as script
                script_content = '\n\n'.join(paragraphs)
                
                # Change extension to .txt
                new_filepath = filepath.rsplit('.', 1)[0] + '.txt'
                with open(new_filepath, 'w', encoding='utf-8') as f:
                    f.write(script_content)
                
                # Remove original subtitle file
                os.remove(filepath)
                
                return new_filepath
            
            elif output_format == "txt":
                # Just clean and save as txt
                if 'WEBVTT' in content[:100]:
                    cleaned = self.clean_webvtt_to_script(content)
                else:
                    cleaned = self.clean_srt_to_script(content)
                
                new_filepath = filepath.rsplit('.', 1)[0] + '.txt'
                with open(new_filepath, 'w', encoding='utf-8') as f:
                    f.write(cleaned)
                
                os.remove(filepath)
                return new_filepath
            
            # Keep original format (srt)
            return filepath
            
        except Exception as e:
            self.signals.log.emit(f"Warning: Could not post-process subtitle: {e}")
            return filepath
    
    def run(self):
        try:
            ydl_opts = self.options.copy()
            ydl_opts['progress_hooks'] = [self.progress_hook]
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Get video info first
                info = ydl.extract_info(self.url, download=False)
                title = info.get('title', 'Unknown')
                
                # Download subtitles
                ydl.download([self.url])
                
                # Use the provided download path
                download_path = self.download_path
                if not download_path:
                    # Fallback: try to extract from options
                    outtmpl = ydl_opts.get('outtmpl', '')
                    if isinstance(outtmpl, str):
                        download_path = os.path.dirname(outtmpl) or os.getcwd()
                    else:
                        download_path = os.getcwd()
                
                base_name = re.sub(r'[^\w\s-]', '', title).strip() if title else "video"
                title_clean = title.replace(' ', '')[:20] if title else ""
                
                # Look for subtitle files
                subtitle_files = []
                langs = ydl_opts.get('subtitleslangs', ['en'])
                
                for lang in langs:
                    for ext in ['.vtt', '.srt']:
                        potential_file = os.path.join(download_path, f"{base_name}.{lang}{ext}")
                        if os.path.exists(potential_file):
                            subtitle_files.append(potential_file)
                
                # Also check for auto-generated subtitles
                try:
                    for filename in os.listdir(download_path):
                        if filename.endswith(('.vtt', '.srt')):
                            filepath = os.path.join(download_path, filename)
                            # Check if file was recently created (within last 5 minutes)
                            if os.path.getmtime(filepath) > (time.time() - 300):
                                if filepath not in subtitle_files:
                                    subtitle_files.append(filepath)
                except Exception as e:
                    self.signals.log.emit(f"Warning: Could not scan directory: {e}")
                
                # Post-process each file
                if subtitle_files:
                    for filepath in subtitle_files:
                        if os.path.exists(filepath):
                            new_path = self.post_process_subtitle(filepath, self.output_format)
                            self.signals.log.emit(f"Saved: {os.path.basename(new_path)}")
                else:
                    self.signals.log.emit("No subtitle files found. They may not be available for this video.")
                
                self.signals.log.emit(f"Successfully processed subtitles for: {title}")
                
        except Exception as e:
            self.signals.error.emit(str(e))
        finally:
            self.signals.finished.emit()


class YouTubeSubtitleDownloader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Subtitle Downloader")
        self.setMinimumSize(700, 550)
        self.resize(800, 650)
        
        self.config = self.load_config()
        self.thread_pool = QThreadPool()
        self.current_worker = None
        self.is_downloading = False
        
        self.setup_ui()
        self.setup_shortcuts()
        self.apply_styles()
        
    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        container = QWidget()
        self.content_layout = QVBoxLayout(container)
        self.content_layout.setSpacing(15)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        # Title
        title_label = QLabel("YouTube Subtitle Downloader")
        title_font = QFont()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.content_layout.addWidget(title_label)
        
        # URL Section
        url_group = QGroupBox("YouTube URL")
        url_layout = QVBoxLayout(url_group)
        
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste YouTube URL here...")
        self.url_input.setMinimumHeight(35)
        url_layout.addWidget(self.url_input)
        
        self.content_layout.addWidget(url_group)
        
        # Subtitle Options
        subtitle_group = QGroupBox("Subtitle Options")
        subtitle_layout = QVBoxLayout(subtitle_group)
        
        self.auto_subtitle_checkbox = QCheckBox("Download auto-generated subtitles (if manual not available)")
        self.auto_subtitle_checkbox.setChecked(self.config["auto_subtitles"])
        subtitle_layout.addWidget(self.auto_subtitle_checkbox)
        
        subtitle_layout.addWidget(QLabel("Languages (comma-separated codes: en,es,fr):"))
        self.subtitle_lang_input = QLineEdit()
        self.subtitle_lang_input.setText(",".join(self.config["subtitle_languages"]))
        self.subtitle_lang_input.setPlaceholderText("en")
        subtitle_layout.addWidget(self.subtitle_lang_input)
        
        subtitle_layout.addWidget(QLabel("Output Format:"))
        self.format_combo = QComboBox()
        self.format_combo.addItem("Script (Clean Text)", "script")
        self.format_combo.addItem("Plain Text", "txt")
        self.format_combo.addItem("SRT (Original)", "srt")
        
        # Set saved format
        saved_format = self.config.get("output_format", "script")
        index = self.format_combo.findData(saved_format)
        if index >= 0:
            self.format_combo.setCurrentIndex(index)
        
        subtitle_layout.addWidget(self.format_combo)
        
        subtitle_layout.addWidget(QLabel("Available language codes: " + ", ".join(SUBTITLE_LANGS)))
        
        self.content_layout.addWidget(subtitle_group)
        
        # Download Path
        path_group = QGroupBox("Download Location")
        path_layout = QHBoxLayout(path_group)
        
        self.path_input = QLineEdit()
        self.path_input.setText(self.config["download_path"])
        path_layout.addWidget(self.path_input, 1)
        
        browse_btn = QPushButton("Browse")
        browse_btn.setFixedWidth(100)
        browse_btn.clicked.connect(self.browse_path)
        path_layout.addWidget(browse_btn)
        
        self.content_layout.addWidget(path_group)
        
        # Action Buttons
        button_layout = QHBoxLayout()
        
        self.download_btn = QPushButton("Download Subtitles (Ctrl+D)")
        self.download_btn.setMinimumHeight(45)
        self.download_btn.clicked.connect(self.start_download)
        button_layout.addWidget(self.download_btn)
        
        paste_btn = QPushButton("Paste URL (Ctrl+V)")
        paste_btn.setMinimumHeight(45)
        paste_btn.clicked.connect(self.paste_url)
        button_layout.addWidget(paste_btn)
        
        clear_btn = QPushButton("Clear (Ctrl+L)")
        clear_btn.setMinimumHeight(45)
        clear_btn.clicked.connect(self.clear_all)
        button_layout.addWidget(clear_btn)
        
        self.content_layout.addLayout(button_layout)
        
        # Log Section
        log_group = QGroupBox("Download Log")
        log_layout = QVBoxLayout(log_group)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(200)
        self.log_text.setPlaceholderText("Download logs will appear here...")
        log_layout.addWidget(self.log_text)
        
        self.content_layout.addWidget(log_group)
        
        # Shortcuts label
        shortcuts_label = QLabel("Shortcuts: Ctrl+D = Download | Ctrl+V = Paste URL | Ctrl+L = Clear | Ctrl+Q = Quit")
        shortcuts_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = shortcuts_label.font()
        font.setPointSize(9)
        shortcuts_label.setFont(font)
        self.content_layout.addWidget(shortcuts_label)
        
        self.content_layout.addStretch()
        
        scroll.setWidget(container)
        main_layout.addWidget(scroll)
        
    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #2b2b2b;
            }
            QWidget {
                background-color: #2b2b2b;
                color: #ffffff;
                font-size: 11px;
            }
            QGroupBox {
                border: 2px solid #3d3d3d;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QLineEdit {
                background-color: #3d3d3d;
                border: 1px solid #555555;
                border-radius: 3px;
                padding: 5px;
                color: #ffffff;
            }
            QLineEdit:focus {
                border: 1px solid #0078d4;
            }
            QPushButton {
                background-color: #0078d4;
                border: none;
                border-radius: 3px;
                padding: 8px 15px;
                color: #ffffff;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1084d9;
            }
            QPushButton:pressed {
                background-color: #006cbd;
            }
            QPushButton:disabled {
                background-color: #555555;
                color: #888888;
            }
            QComboBox {
                background-color: #3d3d3d;
                border: 1px solid #555555;
                border-radius: 3px;
                padding: 5px;
                color: #ffffff;
                min-height: 30px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #3d3d3d;
                color: #ffffff;
                selection-background-color: #0078d4;
            }
            QCheckBox {
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 3px;
                border: 2px solid #555555;
                background-color: #3d3d3d;
            }
            QCheckBox::indicator:checked {
                background-color: #0078d4;
                border-color: #0078d4;
            }
            QTextEdit {
                background-color: #1e1e1e;
                border: 1px solid #555555;
                border-radius: 3px;
                color: #d4d4d4;
                font-family: Consolas, Monaco, monospace;
            }
            QScrollArea {
                border: none;
            }
            QScrollBar:vertical {
                background-color: #2b2b2b;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: #555555;
                border-radius: 6px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #666666;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QLabel {
                color: #ffffff;
            }
        """)
        
    def setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+D"), self).activated.connect(self.start_download)
        QShortcut(QKeySequence("Ctrl+V"), self).activated.connect(self.paste_url)
        QShortcut(QKeySequence("Ctrl+L"), self).activated.connect(self.clear_all)
        QShortcut(QKeySequence("Ctrl+Q"), self).activated.connect(self.close)
        self.url_input.returnPressed.connect(self.start_download)
        
    def browse_path(self):
        path = QFileDialog.getExistingDirectory(self, "Select Download Folder", self.path_input.text())
        if path:
            self.path_input.setText(path)
            
    def paste_url(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text()
        if text:
            self.url_input.setText(text)
            
    def clear_all(self):
        self.url_input.clear()
        self.log_text.clear()
        
    def load_config(self):
        config_path = Path.home() / ".youtube_subtitle_downloader_config.json"
        if config_path.exists():
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    return {**DEFAULT_CONFIG, **config}
            except Exception:
                pass
        return DEFAULT_CONFIG.copy()
        
    def save_config(self):
        config = {
            "download_path": self.path_input.text(),
            "subtitle_languages": [lang.strip() for lang in self.subtitle_lang_input.text().split(",") if lang.strip()],
            "auto_subtitles": self.auto_subtitle_checkbox.isChecked(),
            "output_format": self.format_combo.currentData()
        }
        
        config_path = Path.home() / ".youtube_subtitle_downloader_config.json"
        try:
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception:
            pass
            
    def log(self, message):
        self.log_text.append(message)
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        
    def update_progress(self, d):
        if d['status'] == 'downloading':
            self.log(f"Downloading... {d.get('downloaded_bytes', 0)} bytes")
        elif d['status'] == 'finished':
            self.log("Download finished, processing...")
            
    def download_finished(self):
        self.is_downloading = False
        self.download_btn.setEnabled(True)
        self.download_btn.setText("Download Subtitles (Ctrl+D)")
        self.current_worker = None
        self.log("✓ Complete!")
        
    def download_error(self, error_msg):
        self.log(f"Error: {error_msg}")
        self.download_finished()
        
    def start_download(self):
        if self.is_downloading:
            self.log("Download already in progress...")
            return
            
        url = self.url_input.text().strip()
        if not url:
            self.log("Please enter a YouTube URL")
            return
            
        if not re.match(r'^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+', url):
            self.log("Invalid YouTube URL")
            return
            
        download_path = self.path_input.text()
        os.makedirs(download_path, exist_ok=True)
        
        langs = [lang.strip() for lang in self.subtitle_lang_input.text().split(",") if lang.strip()]
        if not langs:
            langs = ['en']
            
        output_format = self.format_combo.currentData()
        
        ydl_opts = {
            'outtmpl': os.path.join(download_path, '%(title)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            'writesubtitles': True,
            'subtitleslangs': langs,
            'writeautomaticsub': self.auto_subtitle_checkbox.isChecked(),
            'skip_download': True,
            'subtitlesformat': 'srt/vtt/best',
        }
        
        self.is_downloading = True
        self.download_btn.setEnabled(False)
        self.download_btn.setText("Downloading...")
        
        self.log(f"Starting subtitle download...")
        self.log(f"URL: {url}")
        self.log(f"Languages: {', '.join(langs)}")
        self.log(f"Output format: {output_format}")
        self.log(f"Download path: {download_path}")
        self.log("-" * 50)
        
        self.save_config()
        
        self.current_worker = DownloadWorker(url, ydl_opts, output_format, download_path)
        self.current_worker.signals.progress.connect(self.update_progress)
        self.current_worker.signals.finished.connect(self.download_finished)
        self.current_worker.signals.error.connect(self.download_error)
        self.current_worker.signals.log.connect(self.log)
        self.thread_pool.start(self.current_worker)
        
    def closeEvent(self, event):
        if self.is_downloading:
            reply = QMessageBox.question(
                self,
                "Download in Progress",
                "A download is in progress. Are you sure you want to quit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = YouTubeSubtitleDownloader()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()