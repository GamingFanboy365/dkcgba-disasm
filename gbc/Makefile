# Donkey Kong Country for Game Boy Color, made from your own GBA ROM. See README.md
#
#   make                 build/dkc_us.gbc from ../baserom_us.gba
#   make VERSION=eu      or jp: from the other versions

VERSION ?= us
PYTHON  ?= python3
RGBDS   ?=

BASEROM := ../baserom_$(VERSION).gba
OUT     := build/$(VERSION)
ROM     := build/dkc_$(VERSION).gbc
SOURCES := $(wildcard src/*.asm)
OBJECTS := $(SOURCES:src/%.asm=$(OUT)/%.o) $(OUT)/data.o
TOOLS   := $(wildcard tools/*.py)

.PHONY: all clean
.DELETE_ON_ERROR:

all: $(ROM)

$(ROM): $(OBJECTS)
	$(RGBDS)rgblink -d -p 0xFF -n $(OUT)/dkc.sym -m $(OUT)/dkc.map -o $@ $(OBJECTS)
	$(RGBDS)rgbfix -v -C -m MBC5 -p 0xFF -t "DKC GBA" $@
	@echo "Made $@"

$(OUT)/%.o: src/%.asm $(wildcard src/*.inc) $(OUT)/data.inc
	$(RGBDS)rgbasm -Wall -I src/ -I $(OUT)/ -o $@ $<

$(OUT)/data.o: $(OUT)/data.inc
	$(RGBDS)rgbasm -I $(OUT)/ -o $@ $(OUT)/data.asm

$(OUT)/data.inc: $(TOOLS) $(BASEROM)
	$(PYTHON) tools/convert.py $(VERSION) $(OUT)

$(BASEROM):
	@echo "Put your own Donkey Kong Country ROM for GBA at $(BASEROM) first. See README.md"; false

clean:
	rm -f $(ROM)
	rm -f $(OUT)/*
