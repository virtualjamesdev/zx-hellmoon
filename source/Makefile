# Hellmoon: see README.md
SHELL = /bin/bash
.SHELLFLAGS = -o pipefail -c
PY = python3
E = tools/engine
TESTS = path walk things known fuzz deaths demo title tape music
# the same again on a +3, where other memory is slow and the ROM is a different one (the +2A is the same machine with a tape recorder instead of the disk drive)
PLUS3 = fuzz3 demo3 title3 tape3 disk3
.PHONY: all test disk film clean $(TESTS) $(PLUS3)
all: release/hellmoon.szx release/hellmoon.tap release/hellmoon-plus3.dsk
SOURCES = VERSION $(wildcard src/*.asm src/*.inc $(E)/*.py tools/title/*.py tools/art/screen/*.py assets/* assets/*/*)
release/hellmoon.szx: $(SOURCES)
	mkdir -p build release
	$(PY) $(E)/hellmoon.py
	cp build/hellmoon.szx $@
release/hellmoon.tap: $(SOURCES)
	mkdir -p build release
	$(PY) $(E)/tape.py
	cp build/hellmoon.tap $@
release/hellmoon-plus3.dsk: $(SOURCES)
	mkdir -p build release
	$(PY) $(E)/disk.py
	cp build/hellmoon-plus3.dsk $@
# every test ends with an error if something is wrong
test: $(TESTS) $(PLUS3)
	@echo "All tests passed"
$(PLUS3): %3: | build
	ZXMODEL=plus3 $(MAKE) --no-print-directory $*
$(TESTS): | build
build:
	mkdir -p build
path:
	$(PY) $(E)/geotest.py path | tail -1
walk:
	$(PY) $(E)/geotest.py 1 700 game things | tail -2
things:
	$(PY) $(E)/geotest.py 4 700 game things weapon | tail -2
known:
	$(PY) $(E)/known.py 7 1500 game things | tail -3
	$(PY) $(E)/known.py 3 1500 game weapon | tail -3
fuzz:
	$(PY) $(E)/fuzz.py 1 90 | tail -4
deaths:
	DEATHS=.5 $(PY) $(E)/fuzz.py 2 90 | tail -4
demo:
	$(PY) $(E)/demo.py | tail -2
title:
	$(PY) tools/title/check.py | tail -4
tape:
	$(PY) $(E)/tape.py test | tail -4
disk:
	$(PY) $(E)/disk.py test | tail -4
music:
	$(PY) tools/sound/listen.py check | tail -7

film:
	mkdir -p build
	$(PY) $(E)/film.py shoot 116
	$(PY) $(E)/film.py count
clean:
	rm -rf build
# web page, videos, pictures, the public repository
-include tools/media.mk
