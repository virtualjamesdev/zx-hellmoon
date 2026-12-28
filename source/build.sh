#!/bin/sh
# Makes the graphics, compiles the game and packs it onto a tape and a +3 disk. See README.md for what it needs.
set -e
cd "$(dirname "$0")"
make all
ls -l release
