"""Run TidyOne independently: python -m apps.tidy_one.main"""
import tkinter as tk
from .ui.app import TidyOneApp

def main():
    window = tk.Tk()
    window.title("TidyOne — Ranger mon dossier")
    window.geometry("1050x680")
    window.minsize(760, 480)
    TidyOneApp(window)
    window.mainloop()

if __name__ == "__main__":
    main()
