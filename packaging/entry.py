"""Entry point of the installed app (PyInstaller)."""
import multiprocessing
from reelagents.__main__ import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
