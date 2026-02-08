# YouTube Subtitle Downloader

A simple, focused tool to download and convert YouTube subtitles to clean, readable scripts using PyQt6.

## Features

- **Clean Script Format**: Converts WebVTT/SRT to readable text without timestamps or duplicates
- **Multiple Languages**: Download subtitles in multiple languages
- **Auto-generated Subtitles**: Option to download auto-generated subtitles when manual ones aren't available
- **Dark Theme**: Modern dark mode interface
- **Keyboard Shortcuts**: Quick access with Ctrl+D, Ctrl+V, Ctrl+L
- **Three Output Formats**:
  - **Script**: Clean paragraphs (best for reading)
  - **Plain Text**: Continuous text
  - **SRT**: Original subtitle format

## Installation

### Option 1: Use the Pre-built Executable
1. Download `YouTube Subtitle Downloader.exe` from the `dist` folder
2. Run it directly on Windows

### Option 2: Run from Source

```bash
pip install -r requirements.txt
python youtube_downloader.py
```

## Usage

1. Paste a YouTube URL (Ctrl+V)
2. Select subtitle language(s) - e.g., `en`, `es`, or `en,es,fr`
3. Choose output format
4. Click Download (Ctrl+D)

### Available Languages
`en`, `es`, `es`, `de`, `it`, `pt`, `ru`, `ja`, `ko`, `zh`, `ar`, `hi`

### Keyboard Shortcuts
- **Ctrl+D** - Download
- **Ctrl+V** - Paste URL
- **Ctrl+L** - Clear
- **Ctrl+Q** - Quit

## Output

Saved to `~/Downloads/YouTubeScripts/` by default (configurable).

## Building

```bash
pip install pyinstaller
python -m PyInstaller YouTube Subtitle Downloader.spec
```

## License

For educational purposes only. Respect YouTube's Terms of Service.