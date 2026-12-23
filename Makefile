# Disassemble your own ROMs into asm/, rebuild them, and check the result is byte-identical.
# Needs: python3 + capstone, binutils-arm-none-eabi, and baserom_<ver>.gba in the repo root.
# asm/<ver>/ is generated from your ROM and is not part of the repository.
VERSIONS := us eu jp
AS       := arm-none-eabi-as
LD       := arm-none-eabi-ld
OBJCOPY  := arm-none-eabi-objcopy
GENDEPS  := tools/gen_asm.py tools/common.py tools/symbols.py tools/actors.py tools/fields.py symbols/structs.txt

all: $(VERSIONS:%=build/%.gba)
	@sha1sum -c checksums.sha1

# build one version:  make us
$(VERSIONS): %: build/%.gba
	@grep ' build/$*.gba' checksums.sha1 | sha1sum -c -

asm/%/rom.s: baserom_%.gba symbols/%.sym $(GENDEPS)
	python3 tools/gen_asm.py $*

build/%.gba: asm/%/rom.s asm/macros.inc
	@mkdir -p build
	$(AS) -mcpu=arm7tdmi -I . -o build/$*.o asm/$*/rom.s
	$(LD) -Ttext=0x08000000 -e 0x08000000 -o build/$*.elf build/$*.o
	$(OBJCOPY) -O binary build/$*.elf $@

# refresh the progress table in README.md
progress: $(VERSIONS:%=asm/%/rom.s)
	python3 tools/symbols.py progress --write

# write graphics, levels, music and text of your ROMs to extracted/ (needs Pillow and numpy)
extract:
	python3 tools/extract.py all

clean:
	rm -rf build $(VERSIONS:%=asm/%)

.PHONY: all progress extract clean $(VERSIONS)
.PRECIOUS: asm/%/rom.s
