# -*- coding: utf-8 -*-
"""Scrub absolute paths, usernames, and emails from a text file so a derivative
could be shared without leaking personal information. Prompt text itself is
still never committed; this is a safety net for any optional excerpt.
Usage: python sanitize.py <infile> <outfile>"""
import re, sys

def scrub(s):
    s = re.sub(r"[A-Za-z]:\\Users\\[^\\\s\"]+", r"C:\\Users\\<user>", s)   # Windows user paths
    s = re.sub(r"/(?:home|Users)/[^/\s\"]+", "/home/<user>", s)             # POSIX user paths
    s = re.sub(r"[A-Za-z]:\\[^\s\"]+", "<path>", s)                          # other abs Windows paths
    s = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "<email>", s)               # emails
    s = re.sub(r"\bjucmn\b", "<user>", s, flags=re.I)                        # known username
    return s

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python sanitize.py <infile> <outfile>")
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        data = f.read()
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(scrub(data))
    print("sanitised ->", sys.argv[2])
