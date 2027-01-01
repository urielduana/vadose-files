# Files

Find files by name, and OneDrive documents by the text inside them.

## What it adds

- A word index of the documents in `~/OneDrive`, kept on this machine
- Files and folders named like passwords, keys or recovery codes are never indexed
- Folders listed in `~/.config/vadose-files/skip`, one per line and relative to `~/OneDrive`, are found by name only

## Install

```bash
omarchy plugin add https://github.com/urielduana/vadose-files.git --enable
```

## Remove

```bash
omarchy plugin remove vadose.files
```

## Requirements

- `fd`, `fzf`, `gawk`, `wl-clipboard`, ImageMagick, Python 3
- `pdftotext` (poppler) for the text of PDFs
- `ffmpeg` and Pillow (`python-pillow`) for image and media previews
- Made on Omarchy 4.6

## Origin and license

A modified version of [omarchy-files](https://github.com/crmne/omarchy-files) by Carmine Paolino, taken at `d6ba5c1`. Its history is kept here. MIT, see `LICENSE`. Report problems with this version here, not to the original author.
