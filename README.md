# VOC Toolset

A collection of small Windows-focused utility apps built in Python + PySide6.  
Each tool solves a very specific annoyance: killing browsers, batch renaming, scraping pages, converting videos, filling DOCX templates, etc.

All tools live inside `tools/` and can be launched individually.

---

## MAIN WINDOW
![Main Window](assets/main_window.png)

---

# 🔧 Included Tools

## 1. Browser Killer
Force-terminates Chrome, Edge, Firefox, Brave, Opera, Vivaldi, and others using `taskkill /F`.

- Detects running browsers via `tasklist`
- Kills every instance + child process
- Windows-only  
- Perfect for automation or cleanup scripts

![Browser Killer](assets/browser_killer.png)

---

## 2. Bulk File Renamer
Powerful renamer with:
- Number or letter sequences  
- Zero-padding  
- Recursive folders  
- “First file per directory” mode  
- Extension filtering  
- Preview before running  

![File Renamer](assets/file_renamer.png)

---

## 3. Simple Web Scraper
Lightweight HTML scraper with:
- Optional CSS selector  
- Custom presets  
- Title, headlines, and links extraction  
- Link export to CSV  
- Spoofs browser headers to bypass simple blocks  

![Web Scraper](assets/web_scraper.png)

---

## 4. Video Converter (FFmpeg GUI)
A clean GUI wrapper over FFmpeg with:
- H.264 / H.265 / Copy  
- CRF + presets  
- Resolution scaling (1080p/720p/custom)  
- FPS control  
- Audio control or mute  
- Live command preview  
- Auto-install FFmpeg on Windows  

![Video Converter](assets/video_converter.png)

---

## 5. DOCX Annotator / Auto-Filler
For filling Word templates with placeholders like:

``{{name}}`` → "John"  
``{{date}}`` → "2025-06-12"  
``{{amount}}`` → "$129.00"

Features:
- Load any `.docx` file  
- Auto-detect placeholders  
- Fill values dynamically  
- Export the final document  
- Perfect for receipts, invoices, certificates, mail merges  

![DOCX Annotator](assets/docx_filler.png)

---