# Verilator Makefile for blink.v

VERILATOR = verilator
VERILATOR_FLAGS = -Wall --trace --cc --exe --build -GTHRESHOLD=5

.PHONY: all run clean

all: build/Vblink

build/Vblink: blink.v main.cpp
	$(VERILATOR) $(VERILATOR_FLAGS) -Mdir build blink.v main.cpp

run: all
	./build/Vblink

clean:
	rm -rf build blink.vcd
