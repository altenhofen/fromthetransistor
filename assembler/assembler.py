#!/usr/bin/env python3

"""
Simple assembler for a hypothetical instruction set architecture (ISA) based on a 32-bit word size.
This assembler supports a small set of instructions and encodes them into binary format.

It's losely inspired by RISC-V/ARM v7.

To run any assembly file, use:
    python assembler.py <assembly_file>

"""

import sys

OPCODES = {
    'ADD': 0x00,
    'SUB': 0x01,
    'MUL': 0x02,
    'DIV': 0x03,
    'LOAD': 0x10,
    'STORE': 0x11,
    'JUMP': 0x20,
    'BEQ': 0x21,
    'BNE': 0x22,
}   

CONDITION_CODES = {
    'EQ': 0x00,
    'NE': 0x01,
    'GT': 0x02,
    'LT': 0x03,
}

WORD_SIZE_BITS = 32
OPCODE_BITS = 4
CONDITION_CODE_BITS = 4
REGISTER_BITS = WORD_SIZE_BITS - OPCODE_BITS - CONDITION_CODE_BITS

def assemble_instruction(instruction: str) -> int:
    """
    Assemble a single instruction into its binary representation.

    The instruction format is as follows: 
    [ OPCODE (4 bits) | CONDITION_CODE (4 bits) | OPERANDS (24 bits) ]
    For example, the instruction "ADD R1, R2, R3" would be encoded as:
    OPCODE = 0x00 (for ADD)
    CONDITION_CODE = 0x00 (for always)
    OPERANDS = R1 (1) | R2 (2) | R3 (3) -> 0x010203

    The final instruction word would be: (0x00 << 28) | (0x00 << 24) | 0x010203 = 0x00010203
    """
    parts = instruction.strip().split()
    if not parts:
        raise ValueError("Empty instruction")

    opcode_str = parts[0].upper()
    if opcode_str not in OPCODES:
        raise ValueError(f"Unknown opcode: {opcode_str}")

    opcode = OPCODES[opcode_str]
    condition_code = 0  # Default condition code

    operands = 0
    for operand in parts[1:]:
        operand = operand.strip().rstrip(',')
        if not operand:
            continue
        if operand.startswith('R'):
            reg_num = int(operand[1:])
            if reg_num < 0 or reg_num >= (1 << REGISTER_BITS):
                raise ValueError(f"Register number out of range: {reg_num}")
            operands = (operands << REGISTER_BITS) | reg_num
        else:
            # Assume it's an immediate value
            imm_value = int(operand, 0)
            operands = (operands << REGISTER_BITS) | (imm_value & ((1 << REGISTER_BITS) - 1))

    instruction_word = (opcode << (CONDITION_CODE_BITS + REGISTER_BITS)) | (condition_code << REGISTER_BITS) | operands
    return instruction_word

def execute_instruction(instruction_word: int):
    """
    Placeholder function to execute a binary instruction.
    In a real implementation, this would decode the instruction and perform the appropriate operation.
    """
    opcode = (instruction_word >> (CONDITION_CODE_BITS + REGISTER_BITS)) & ((1 << OPCODE_BITS) - 1)
    condition_code = (instruction_word >> REGISTER_BITS) & ((1 << CONDITION_CODE_BITS) - 1)
    operands = instruction_word & ((1 << REGISTER_BITS) - 1)

    print(f"Executing instruction: opcode={opcode}, condition_code={condition_code}, operands={operands}")

def assemble_file(instructions):
    """
    Assemble a list of instruction strings into their binary representations.
    Skips empty lines and comments.

    """
    binary_instructions = []
    for instr in instructions:
        if instr.strip() and not instr.strip().startswith('#'):  # Skip empty lines and comments
            try:
                binary_instr = assemble_instruction(instr)
                binary_instructions.append(binary_instr)
            except ValueError as e:
                print(f"Error assembling instruction '{instr.strip()}': {e}")
                sys.exit(1)
    # Output the binary instructions in hexadecimal format
    for instr in binary_instructions:
        print(f"{instr:08X}")
        execute_instruction(instr)

def main():
    if len(sys.argv) != 2:
        print("Usage: assembler.py <assembly_file>")
        sys.exit(1)

    assembly_file = sys.argv[1]
    with open(assembly_file, 'r') as f:
        instructions = f.readlines()

    assemble_file(instructions)



if __name__ == "__main__":
    main()