# tools/open_browser/main.py
import webbrowser

def main():
    print("Opening Google Chrome (or default browser) to Google...")
    webbrowser.open_new_tab("https://www.google.com")

if __name__ == "__main__":
    main()
