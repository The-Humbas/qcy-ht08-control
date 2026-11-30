import os
import sys

# Sob pythonw.exe no Windows, stdout/stderr iniciam como None e quebram loggers de bibliotecas HTTP/GUI.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from backend.app import main

if __name__ == "__main__":
    main()
