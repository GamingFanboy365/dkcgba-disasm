# Take your own ROMs apart into asm/ (code) and data/ (graphics, levels, music, text, tables), and build ROMs from that.
# Needs: python3 with capstone, Pillow and numpy; a C compiler; binutils-arm-none-eabi; baserom_<ver>.gba in the repo root.
# asm/<ver>/ and data/<ver>/ are made from your ROM and are not part of the repository. data/<ver>/ is yours to edit: make
# writes it once and leaves it alone after that. See docs/building.md.
VERSIONS  := us eu jp
AS        := arm-none-eabi-as
LD        := arm-none-eabi-ld
OBJCOPY   := arm-none-eabi-objcopy
GENDEPS   := $(addprefix tools/,gen_asm.py common.py symbols.py actors.py fields.py romdata.py songs.py) symbols/structs.txt
SPLITDEPS := $(addprefix tools/,split.py formats.py codec.py codec.c)
DATAFILES  = $(shell find data/$(1) -type f 2>/dev/null)

all: $(VERSIONS)

# build one version:  make us
$(VERSIONS): %: build/%.gba
	@python3 tools/build_data.py $* --check

asm/%/rom.s: baserom_%.gba symbols/%.sym $(GENDEPS)
	python3 tools/gen_asm.py $*

data/%/.original.json: asm/%/rom.s $(SPLITDEPS)
	python3 tools/split.py $*

.SECONDEXPANSION:
build/%.gba: asm/%/rom.s asm/macros.inc data/%/.original.json tools/build_data.py $$(call DATAFILES,$$*)
	python3 tools/build_data.py $*
	$(AS) -mcpu=arm7tdmi -I . -o build/$*.o asm/$*/rom.s
	$(LD) -Ttext=0x08000000 -e 0x08000000 -o build/$*.elf build/$*.o
	$(OBJCOPY) -O binary build/$*.elf build/$*.raw
	python3 tools/build_data.py $* --finish

# refresh the progress table in README.md
progress: $(VERSIONS:%=build/%.gba)
	python3 tools/symbols.py progress --write

# write pictures, maps, songs and sounds to look at to extracted/
extract:
	python3 tools/extract.py all

# leaves data/ alone, because it may hold your changes
clean:
	rm -rf build $(VERSIONS:%=asm/%)

.PHONY: all progress extract clean $(VERSIONS)
.PRECIOUS: asm/%/rom.s data/%/.original.json
