# from_the_transistor

Following the repo geohot/fromthetransistor in a loosely manner.

```
blink/ # a simple program that blinks an LED, written in verilog
uart/ # a simple UART implementation, written in verilog
assembler/ # the assembler that translates assembly code to binary instructions
```
The Assembler is written in Python and can be run with `python assembler.py sample.s`, where `sample.s` is an assembly file containing instructions. The assembler will output the binary instructions in hexadecimal format.

It currently doesn't execute the instructions, but it can be extended to do so by implementing a simple CPU emulator that can interpret the binary instructions and perform the corresponding operations, which I'm planning to do in the future by following the ARMv7 spec found at [https://developer.arm.com/documentation/ddi0406/c/](https://developer.arm.com/documentation/ddi0406/c/).
