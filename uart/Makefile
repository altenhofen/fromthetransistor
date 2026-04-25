# Verilator Makefile for uart.v

VERILATOR = verilator
VERILATOR_FLAGS = -Wall --trace --cc --exe --build -GTICKS_PER_BIT=10

.PHONY: all run clean

all: build/Vuart

build/Vuart: uart.v main.cpp
	$(VERILATOR) $(VERILATOR_FLAGS) -Mdir build uart.v main.cpp

run: all
	./build/Vuart

clean:
	rm -rf build uart.vcd
