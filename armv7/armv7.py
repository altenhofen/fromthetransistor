#!/usr/bin/env python3

"""
    ARMv7-A CPU Emulator.
    The word size is 32 bits, and the instruction set is variable-length (16 or 32 bits).

    An example ASM program to output "Hello!" to the console:
    ```asm
    globl _start
    _start:
    ldr r0,=0x101f1000
    @ ASCII codes stored
    @ at [r0] get printed
    mov r1, #'h' @ 'h'
    str r1,[r0]
    mov r1, #'e' @ 'e'
    str r1,[r0]
    mov r1, #'l' @ 'l'
    str r1,[r0]
    mov r1, #'l' @ 'l'
    str r1,[r0]
    mov r1, #'o' @ 'o'
    str r1,[r0]
    ```

    This program loads the address of the console output register (0x101f1000) into r0, then stores the ASCII codes for "Hello" into that register, which results in "Hello" being printed to the console.
"""

class Tokenizer:
    """
    We have the following tokens to parse:
    MNEMONIC, REGISTER, IMMEDIATE, LABEL_DEF, LABEL_REF,
    DIRECTIVE, PUNCTUATION, COMMENT, NEWLINE, WHITESPACE, EOF
    """
    def __init__(self, code):
        self.code = code
        self.position = 0
        self.tokens = []
        self.tokenmap = {
            'MNEMONIC': ['ldr', 'mov', 'str', 'add', 'sub', 'mul', 'div', 'and', 'or', 'xor', 'not', 'cmp', 'b', 'bl', 'bx', 'push', 'pop', 'nop'],
            'REGISTER': ['r0', 'r1', 'r2', 'r3', 'r4', 'r5', 'r6', 'r7', 'r8', 'r9', 'r10', 'r11', 'r12', 'sp', 'lr', 'pc'],
            # Immediate values come in four forms:
            #   #123        — decimal constant        (mov r1, #42)
            #   #0x1f       — hex constant            (mov r1, #0xff)
            #   #'h'        — ASCII character literal (mov r1, #'h')
            #   0x101f1000  — bare hex address        (used after '=' in ldr pseudo)
            'IMMEDIATE': lambda s: (
                s.startswith('#') and (
                    s[1:].isdigit() or                                       # #123
                    (len(s) > 3 and s[1:3] == '0x') or                      # #0x1f
                    (len(s) == 4 and s[1] == "'" and s[3] == "'")            # #'h'
                )
            ) or (s.startswith('0x') and len(s) > 2),                       # 0x101f1000
            'LABEL_DEF': lambda s: s.endswith(':'),
            'LABEL_REF': lambda s: s.isidentifier() and not s.endswith(':') and not s.startswith('.'),
            'DIRECTIVE': ['globl', 'section', 'data', 'text', 'align', 'byte', 'word', 'dword'],
            'PUNCTUATION': [',', '[', ']', '{', '}', '='],
            'COMMENT': ['@'],
            'NEWLINE': ['\n'],
            'WHITESPACE': [' ', '\t'],
            'EOF': None
        }
    
    def _peek(self):
        """Return the current character without consuming it, or None at EOF."""
        if self.position < len(self.code):
            return self.code[self.position]
        return None

    def _advance(self):
        """Move the position forward by one character."""
        if self.position < len(self.code):
            self.position += 1

    def _consume_while(self, condition):
        """
        Greedily consume characters as long as condition(char) is True,
        returning the accumulated string. This is the core of a 'maximal munch'
        scanner — always consume the longest possible token.
        """
        result = ''
        while self._peek() is not None and condition(self._peek()):
            result += self._peek()
            self._advance()
        return result

    def tokenize(self):
        """
        Main tokenization loop. Each iteration classifies the current character
        to decide how to consume it. The order of branches matters:
          1. Whitespace — skip silently (not significant in ARMv7 asm)
          2. Comment (@) — skip to end of line
          3. Single-character punctuation — emit immediately and advance
          4. Newline — emit NEWLINE token (used by the parser to delimit instructions)
          5. Everything else — consume a 'word' (identifier/number/literal)
             and classify it among the multi-character token types.
        """
        while self.position < len(self.code):
            current_char = self._peek()
            if current_char in self.tokenmap['WHITESPACE']:
                # Spaces and tabs are not significant; skip them.
                self._consume_while(lambda c: c in self.tokenmap['WHITESPACE'])
                continue
            elif current_char in self.tokenmap['COMMENT']:
                # '@' starts a line comment in ARMv7 assembly; skip to end of line.
                # We stop before '\n' so the newline itself can be emitted as a token.
                self._consume_while(lambda c: c != '\n')
                continue
            elif current_char in self.tokenmap['PUNCTUATION']:
                # Single-character punctuation tokens (,  [  ]  {  }  =).
                # '=' appears in ldr pseudo-instructions: ldr r0,=0x101f1000
                self.tokens.append(('PUNCTUATION', current_char))
                self._advance()
                continue
            elif current_char == '\n':
                # Newlines delimit instructions and must be emitted as tokens.
                # They are handled separately from other whitespace because they
                # are syntactically significant (one instruction per line).
                self.tokens.append(('NEWLINE', '\n'))
                self._advance()
                continue
            else:
                # Consume a multi-character word. The character set includes:
                #   - alphanumerics  (identifiers, numbers, hex digits)
                #   - '#'            (prefix for immediate values: #42, #0xff, #'a')
                #   - '_' and '.'    (label names like _start, directive prefixes like .text)
                #   - ':'            (suffix on label definitions: loop:)
                #   - "'"            (character literals embedded in immediates: #'h')
                word = self._consume_while(lambda c: c.isalnum() or c in ['#', '_', '.', ':', "'"])
                if word in self.tokenmap['MNEMONIC']:
                    self.tokens.append(('MNEMONIC', word))
                elif word in self.tokenmap['REGISTER']:
                    self.tokens.append(('REGISTER', word))
                elif self.tokenmap['IMMEDIATE'](word):
                    # Matches: #123  #0x1f  #'h'  0x101f1000
                    self.tokens.append(('IMMEDIATE', word))
                elif self.tokenmap['LABEL_DEF'](word):
                    # Strip the trailing ':' so the value is just the label name.
                    self.tokens.append(('LABEL_DEF', word[:-1]))
                elif word in self.tokenmap['DIRECTIVE']:
                    # Directives must be checked BEFORE LABEL_REF because directives
                    # are plain identifiers and would otherwise always match LABEL_REF.
                    self.tokens.append(('DIRECTIVE', word))
                elif self.tokenmap['LABEL_REF'](word):
                    # Any remaining identifier is a reference to a label (e.g. a branch target).
                    self.tokens.append(('LABEL_REF', word))
                elif word == '':
                    # Empty word means _consume_while stopped immediately (e.g. at an
                    # unrecognised character). This should not happen after the branches
                    # above handle all known single characters, but guard against it to
                    # avoid an infinite loop.
                    continue
                else:
                    raise ValueError(f"Unknown token: {word}")
        
        self.tokens.append(('EOF', None))
        return self.tokens

    def pretty_print_tokens(self):
        for token_type, value in self.tokens:
            print(f"{token_type}: {value}")


def test_tokenizer():
    code = """
    globl _start
    _start:
    ldr r0,=0x101f1000
    mov r1, #'h'
    str r1,[r0]
    mov r1, #'e'
    str r1,[r0]
    mov r1, #'l'
    str r1,[r0]
    mov r1, #'l'
    str r1,[r0]
    mov r1, #'o'
    str r1,[r0]
    """
    
    tokenizer = Tokenizer(code)
    tokens = tokenizer.tokenize()
    
    expected_tokens = [
        ('NEWLINE', '\n'), ('DIRECTIVE', 'globl'), ('LABEL_REF', '_start'),
        ('NEWLINE', '\n'), ('LABEL_DEF', '_start'), ('NEWLINE', '\n'),
        ('MNEMONIC', 'ldr'), ('REGISTER', 'r0'), ('PUNCTUATION', ','),
        ('PUNCTUATION', '='), ('IMMEDIATE', '0x101f1000'), ('NEWLINE', '\n'),
        ('MNEMONIC', 'mov'), ('REGISTER', 'r1'), ('PUNCTUATION', ','),
        ('IMMEDIATE', "#'h'"), ('NEWLINE', '\n'), ('MNEMONIC', 'str'),
        ('REGISTER', 'r1'), ('PUNCTUATION', ','), ('PUNCTUATION', '['),
        ('REGISTER', 'r0'), ('PUNCTUATION', ']'), ('NEWLINE', '\n'),
        ('MNEMONIC', 'mov'), ('REGISTER', 'r1'), ('PUNCTUATION', ','),
        ('IMMEDIATE', "#'e'"), ('NEWLINE', '\n'), ('MNEMONIC', 'str'),
        ('REGISTER', 'r1'), ('PUNCTUATION', ','), ('PUNCTUATION', '['),
        ('REGISTER', 'r0'), ('PUNCTUATION', ']'), ('NEWLINE', '\n'),
        ('MNEMONIC', 'mov'), ('REGISTER', 'r1'), ('PUNCTUATION', ','),
        ('IMMEDIATE', "#'l'"), ('NEWLINE', '\n'), ('MNEMONIC', 'str'),
        ('REGISTER', 'r1'), ('PUNCTUATION', ','), ('PUNCTUATION', '['),
        ('REGISTER', 'r0'), ('PUNCTUATION', ']'), ('NEWLINE', '\n'),
        ('MNEMONIC', 'mov'), ('REGISTER', 'r1'), ('PUNCTUATION', ','),
        ('IMMEDIATE', "#'l'"), ('NEWLINE', '\n'), ('MNEMONIC', 'str'),
        ('REGISTER', 'r1'), ('PUNCTUATION', ','), ('PUNCTUATION', '['),
        ('REGISTER', 'r0'), ('PUNCTUATION', ']'), ('NEWLINE', '\n'),
        ('MNEMONIC', 'mov'), ('REGISTER', 'r1'), ('PUNCTUATION', ','),
        ('IMMEDIATE', "#'o'"), ('NEWLINE', '\n'), ('MNEMONIC', 'str'),
        ('REGISTER', 'r1'), ('PUNCTUATION', ','), ('PUNCTUATION', '['),
        ('REGISTER', 'r0'), ('PUNCTUATION', ']'), ('NEWLINE', '\n'),
        ('EOF', None)
    ]

    assert tokens[:len(expected_tokens)] == expected_tokens, "Tokenizer output does not match expected tokens."

class Encoder:
    """
    The armv7 instruction set is complex, with many different encoding formats depending on the mnemonic and operand types.
    We are dividing the development process into four stages:
    1. Mirroring the tree of categories of instructions (e.g. data processing, load/store, branch) with a corresponding tree of encoding functions.
    2. Identifying the specific encoding rules for each instruction category.
    3. Condition code encoding
    4. Immediate value encoding (including the ARMv7-specific rotated immediate format)
    5. S-bit encoding (for instructions that set condition flags)
    6. Mode bit encoding (for instructions that have different encodings in ARM vs Thumb mode)
    7. Register encoding (mapping register names to their binary codes)
    8. Shift encoding (for instructions that include a shift operation on a register operand)
    9. Instruction dispatch (mapping mnemonics to their corresponding encoding functions)
    10. Raise errors for unsupported instructions or operand combinations, and handle pseudo-instructions (e.g. ldr with an immediate operand that doesn't fit in the rotated immediate format) by translating them into one or more real instructions.


    The code will use pure functions for the encoding logic, with no mutable state, to make it easier to test and reason about. The Encoder class will simply serve as a namespace for these functions and will handle the overall process of iterating through the tokens and building the machine code output.
    There are several _ prefixed helper functions for encoding specific aspects of the instruction set, such as condition codes, immediate values, and register codes. The main encoding function will dispatch to the appropriate helper based on the mnemonic and operand types of each instruction.
    """

    # ------------------------------------------------------------------
    # Class-level lookup tables (pure data — never mutated)
    # ------------------------------------------------------------------

    # Condition code field (bits 31:28).  Only 'al' (always) is used by
    # default; the table is here for completeness and future extension.
    _COND = {
        'eq': 0b0000, 'ne': 0b0001, 'cs': 0b0010, 'cc': 0b0011,
        'mi': 0b0100, 'pl': 0b0101, 'vs': 0b0110, 'vc': 0b0111,
        'hi': 0b1000, 'ls': 0b1001, 'ge': 0b1010, 'lt': 0b1011,
        'gt': 0b1100, 'le': 0b1101, 'al': 0b1110,
    }

    # Register name → 4-bit code (bits 3:0 / 15:12 / 19:16 depending on field)
    _REG = {
        'r0':   0, 'r1':  1, 'r2':  2,  'r3':  3,
        'r4':   4, 'r5':  5, 'r6':  6,  'r7':  7,
        'r8':   8, 'r9':  9, 'r10': 10, 'r11': 11,
        'r12': 12, 'sp': 13, 'lr': 14,  'pc':  15,
    }

    # Data-processing opcode field (bits 24:21).  See ARM ARM §A5.2.
    _DP_OP = {
        'and': 0b0000, 'xor': 0b0001, 'sub': 0b0010,
        'add': 0b0100, 'or':  0b1100, 'mov': 0b1101,
        'cmp': 0b1010, 'not': 0b1111,
    }

    # ------------------------------------------------------------------
    # Constructor
    # ------------------------------------------------------------------

    def __init__(self, tokens):
        self.tokens  = tokens      # flat list produced by Tokenizer
        self.pos     = 0
        self.output  = bytearray()
        self.labels  = {}          # label name → byte offset in output
        self.patches = []          # (byte_offset, label_name, mnemonic) for forward branches

    # ------------------------------------------------------------------
    # Token-stream helpers
    # ------------------------------------------------------------------

    def _consume_until_newline(self):
        """Return every token up to (but not including) the next NEWLINE or EOF."""
        toks = []
        while self.pos < len(self.tokens) and self.tokens[self.pos][0] not in ('NEWLINE', 'EOF'):
            toks.append(self.tokens[self.pos])
            self.pos += 1
        return toks

    # ------------------------------------------------------------------
    # Pure encoding helpers (static — no side-effects, no shared state)
    # ------------------------------------------------------------------

    @staticmethod
    def _reg(name):
        """Map a register name to its 4-bit code."""
        return Encoder._REG[name]

    @staticmethod
    def _parse_imm(token_value):
        """
        Convert an IMMEDIATE token value to a Python int.

        The Tokenizer produces four forms:
          #123       — decimal constant
          #0x1f      — hexadecimal constant
          #'h'       — ASCII ordinal of the character
          0x101f1000 — bare hex address (after '=' in an ldr pseudo)

        int(s, 0) handles 0x/0o/0b prefixes automatically.
        """
        s = token_value
        if s.startswith("#'") and s.endswith("'"):
            return ord(s[2])    # #'h' → 104
        if s.startswith('#'):
            s = s[1:]           # strip '#' prefix before parsing
        return int(s, 0)

    @staticmethod
    def _encode_rotated_imm(value):
        """
        Encode a 32-bit integer as the 12-bit ARMv7 'rotated immediate' operand2.

        The encoding stores an 8-bit value (imm8) and a 4-bit rotation (rot):
            decoded = imm8  ROR  (2 × rot)

        To encode V we search for a rotation such that rotating V *left* by
        2×rot yields a value that fits in 8 bits (≤ 0xFF).  The 12-bit result
        is packed as {rot[3:0], imm8[7:0]}.

        Raises ValueError if no valid encoding exists.
        """
        value &= 0xFFFFFFFF
        for rot in range(16):
            shift     = (2 * rot) % 32
            candidate = ((value << shift) | (value >> (32 - shift))) & 0xFFFFFFFF
            if candidate <= 0xFF:
                return (rot << 8) | candidate
        raise ValueError(
            f"Value {value:#010x} cannot be encoded as a 12-bit rotated immediate"
        )

    @staticmethod
    def _encode_data_proc(opcode_name, rd, rn, *,
                          operand2_imm=None, operand2_reg=None,
                          s=False, cond='al'):
        """
        Encode a 32-bit ARM data-processing instruction (A1/A2 encoding, §A5.2).

        Exactly one of operand2_imm or operand2_reg must be supplied.

        Bit layout:
          [31:28]  cond
          [27:26]  00
          [25]     I      (1 = immediate operand, 0 = register)
          [24:21]  opcode
          [20]     S      (1 = update condition flags)
          [19:16]  Rn     (first register operand; 0 for MOV/MVN)
          [15:12]  Rd     (destination; 0 for CMP/TST/TEQ/CMN)
          [11:0]   operand2
        """
        base  = (Encoder._COND[cond] << 28) | (Encoder._DP_OP[opcode_name] << 21)
        base |= (1 << 20) if s else 0
        base |= (rn << 16) | (rd << 12)

        if operand2_imm is not None:
            return base | (1 << 25) | Encoder._encode_rotated_imm(operand2_imm)
        else:
            return base | (operand2_reg & 0xF)

    @staticmethod
    def _encode_ldr_str(load, rd, rn, imm_offset=0, cond='al'):
        """
        Encode LDR or STR with a signed 12-bit immediate offset (A1 encoding, §A5.3).

        Bit layout:
          [31:28]  cond
          [27:26]  01     (load/store instruction class)
          [25]     0      (immediate offset, not register)
          [24]     P=1    (pre-index)
          [23]     U      (1 = add offset, 0 = subtract)
          [22]     0      (word, not byte)
          [21]     W=0    (no write-back)
          [20]     L      (1 = load, 0 = store)
          [19:16]  Rn
          [15:12]  Rd
          [11:0]   |imm_offset|
        """
        if imm_offset < 0:
            u_bit, imm12 = 0, (-imm_offset) & 0xFFF
        else:
            u_bit, imm12 = 1,   imm_offset  & 0xFFF
        return (
            (Encoder._COND[cond] << 28) |
            (0b01 << 26)                |   # load/store class
            (1    << 24)                |   # P = pre-index
            (u_bit << 23)               |
            ((1 if load else 0) << 20)  |
            (rn << 16) | (rd << 12)     |
            imm12
        )

    @staticmethod
    def _encode_movw(rd, imm16, cond='al'):
        """
        Encode MOVW Rd, #imm16 — load a 16-bit zero-extended constant into the
        lower half of Rd, zeroing the upper half (A2 encoding).

        Bit layout: cond 0011 0000 imm4 Rd imm12
        The 16-bit immediate is split as {imm4[3:0], imm12[11:0]}.
        """
        imm16 &= 0xFFFF
        imm4   = (imm16 >> 12) & 0xF
        imm12  =  imm16 & 0xFFF
        return (
            (Encoder._COND[cond] << 28) |
            (0b00110000 << 20)          |   # MOVW opcode (bits 27:20)
            (imm4 << 16) | (rd << 12)   |
            imm12
        )

    @staticmethod
    def _encode_movt(rd, imm16, cond='al'):
        """
        Encode MOVT Rd, #imm16 — write a 16-bit constant into the upper half
        of Rd, leaving the lower half unchanged (A1 encoding).

        Bit layout: cond 0011 0100 imm4 Rd imm12
        """
        imm16 &= 0xFFFF
        imm4   = (imm16 >> 12) & 0xF
        imm12  =  imm16 & 0xFFF
        return (
            (Encoder._COND[cond] << 28) |
            (0b00110100 << 20)          |   # MOVT opcode (bits 27:20)
            (imm4 << 16) | (rd << 12)   |
            imm12
        )

    @staticmethod
    def _encode_branch(offset_words, link=False, cond='al'):
        """
        Encode B (branch) or BL (branch-with-link, §A8.8.18/25).

        offset_words is the signed PC-relative displacement measured in 32-bit
        words.  The ARM PC is already 8 bytes (2 words) ahead at execution time,
        so the caller must account for that:
            offset_words = (target_byte - (instr_byte + 8)) // 4

        Bit layout:
          [31:28]  cond
          [27:25]  101
          [24]     L     (1 = BL saves return address in LR, 0 = B)
          [23:0]   signed 24-bit word offset (two's-complement, masked to 24 bits)
        """
        return (
            (Encoder._COND[cond] << 28) |
            (0b101 << 25)               |
            ((1 if link else 0) << 24)  |
            (offset_words & 0xFFFFFF)       # mask to 24 bits (two's-complement)
        )

    @staticmethod
    def _encode_bx(rm, cond='al'):
        """
        Encode BX Rm — branch and exchange instruction set (§A8.8.27).

        The fixed bit pattern 0x012FFF10 encodes the BX opcode; Rm occupies bits [3:0].
        Commonly used for function returns: 'bx lr'.
        """
        return (Encoder._COND[cond] << 28) | 0x012FFF10 | (rm & 0xF)

    @staticmethod
    def _encode_mul(rd, rm, rs, s=False, cond='al'):
        """
        Encode MUL Rd, Rm, Rs — 32×32→32 multiply without accumulate (A1, §A8.8.114).

        Bit layout: cond 0000 000 S Rd (0000) Rs 1001 Rm
          [19:16]  Rd  destination
          [11:8]   Rs  second multiplier
          [7:4]    1001  multiplier signifier
          [3:0]    Rm  first multiplier
        The field at [15:12] must be 0000 (reserved).
        """
        return (
            (Encoder._COND[cond] << 28) |
            ((1 << 20) if s else 0)     |
            (rd << 16) | (rs << 8)      |
            0x90                        |   # bits [7:4] = 1001
            (rm & 0xF)
        )

    @staticmethod
    def _encode_push(reg_list, cond='al'):
        """
        Encode PUSH {reglist} as STMDB SP!, {reglist} (A1, §A8.8.133).

        reg_list is a 16-bit bitmask: bit N is set when register rN is pushed.
        Bit layout: cond 1001 0010 1101 register_list
        """
        return (Encoder._COND[cond] << 28) | 0x092D0000 | (reg_list & 0xFFFF)

    @staticmethod
    def _encode_pop(reg_list, cond='al'):
        """
        Encode POP {reglist} as LDMIA SP!, {reglist} (A1, §A8.8.132).

        Bit layout: cond 1000 1011 1101 register_list
        """
        return (Encoder._COND[cond] << 28) | 0x08BD0000 | (reg_list & 0xFFFF)

    @staticmethod
    def _encode_nop(cond='al'):
        """
        Encode NOP — the dedicated hint instruction (A1, §A8.8.119).

        Bit layout: cond 0011 0010 0000 1111 0000 0000 0000
        """
        return (Encoder._COND[cond] << 28) | 0x0320F000

    # ------------------------------------------------------------------
    # Emit helper
    # ------------------------------------------------------------------

    def _emit(self, word):
        """Append a 32-bit instruction word to the output in little-endian byte order."""
        self.output += word.to_bytes(4, 'little')

    # ------------------------------------------------------------------
    # Two-pass encoding strategy
    # ------------------------------------------------------------------

    def _first_pass(self):
        """
        Scan the token stream without emitting bytes to build the label address
        table (self.labels).  Knowing label addresses before the second pass
        lets us resolve both backward and forward branch targets.

        The only variable-size instruction is the 'ldr Rd, =<addr>' pseudo,
        which expands to MOVW + MOVT (8 bytes).  All other mnemonics are 4 bytes.
        """
        byte_offset = 0
        i = 0
        while i < len(self.tokens):
            tok_type, tok_val = self.tokens[i]
            if tok_type == 'LABEL_DEF':
                # Record the address of the instruction that will follow this label.
                self.labels[tok_val] = byte_offset
            elif tok_type == 'MNEMONIC':
                if tok_val == 'ldr':
                    # Peek ahead on this line to detect the '=' pseudo form
                    j, is_pseudo = i + 1, False
                    while j < len(self.tokens) and self.tokens[j][0] not in ('NEWLINE', 'EOF'):
                        if self.tokens[j] == ('PUNCTUATION', '='):
                            is_pseudo = True
                            break
                        j += 1
                    byte_offset += 8 if is_pseudo else 4
                else:
                    byte_offset += 4
            i += 1

    def _second_pass(self):
        """
        Walk the token stream a second time and emit machine code words.
        Every MNEMONIC token triggers a call to _encode_instruction with the
        remaining tokens on that line.  Non-instruction tokens (labels, directives,
        newlines) are silently skipped — they were already handled in pass 1.
        """
        self.pos = 0
        while self.pos < len(self.tokens):
            tok_type, tok_val = self.tokens[self.pos]

            if tok_type == 'EOF':
                break

            if tok_type in ('NEWLINE', 'WHITESPACE', 'DIRECTIVE', 'LABEL_DEF', 'LABEL_REF'):
                self.pos += 1
                continue

            if tok_type == 'MNEMONIC':
                self.pos += 1                                        # consume mnemonic
                operand_tokens = self._consume_until_newline()
                self._encode_instruction(tok_val, operand_tokens)
                continue

            self.pos += 1   # skip any unexpected token

    def _encode_instruction(self, mnemonic, operand_tokens):
        """
        Dispatch one instruction to its encoding function and emit the result.

        operand_tokens holds all tokens after the mnemonic up to the end of the
        line.  Comma PUNCTUATION tokens are stripped first so that positional
        indexing into ops[] is uniform regardless of instruction format.

        Supported forms and their ARM encoding:
          nop
          mov  Rd, Rm | #imm                  — data processing (MOV/MVN)
          add/sub/and/or/xor  Rd, Rn, Rm|#imm — data processing (three-operand)
          not  Rd, Rm | #imm                  — data processing (MVN, two-operand)
          cmp  Rn, Rm | #imm                  — data processing (sets flags, S=1)
          mul  Rd, Rm, Rs                      — multiply
          ldr  Rd, [Rn, #off]                  — load word (immediate offset)
          ldr  Rd, =imm32                      — pseudo → MOVW Rd, lo16 + MOVT Rd, hi16
          str  Rd, [Rn, #off]                  — store word (immediate offset)
          b/bl label                           — branch (/ with link)
          bx   Rm                              — branch and exchange
          push/pop {reglist}                   — stack operations
        """
        # Strip commas so that indexing ops[0], ops[1], ops[2] is always uniform
        ops = [t for t in operand_tokens if t != ('PUNCTUATION', ',')]

        if mnemonic == 'nop':
            self._emit(self._encode_nop())

        elif mnemonic == 'mov':
            rd = self._reg(ops[0][1])
            if ops[1][0] == 'REGISTER':
                self._emit(self._encode_data_proc('mov', rd, rn=0,
                                                  operand2_reg=self._reg(ops[1][1])))
            else:
                self._emit(self._encode_data_proc('mov', rd, rn=0,
                                                  operand2_imm=self._parse_imm(ops[1][1])))

        elif mnemonic in ('add', 'sub', 'and', 'or', 'xor'):
            # Three-operand form: op Rd, Rn, Rm|#imm
            rd = self._reg(ops[0][1])
            rn = self._reg(ops[1][1])
            if ops[2][0] == 'REGISTER':
                self._emit(self._encode_data_proc(mnemonic, rd, rn,
                                                  operand2_reg=self._reg(ops[2][1])))
            else:
                self._emit(self._encode_data_proc(mnemonic, rd, rn,
                                                  operand2_imm=self._parse_imm(ops[2][1])))

        elif mnemonic == 'not':
            # MVN (bitwise NOT): two-operand, no Rn
            rd = self._reg(ops[0][1])
            if ops[1][0] == 'REGISTER':
                self._emit(self._encode_data_proc('not', rd, rn=0,
                                                  operand2_reg=self._reg(ops[1][1])))
            else:
                self._emit(self._encode_data_proc('not', rd, rn=0,
                                                  operand2_imm=self._parse_imm(ops[1][1])))

        elif mnemonic == 'cmp':
            # Compare: result is discarded, flags are always updated → S=1, Rd=0
            rn = self._reg(ops[0][1])
            if ops[1][0] == 'REGISTER':
                self._emit(self._encode_data_proc('cmp', rd=0, rn=rn, s=True,
                                                  operand2_reg=self._reg(ops[1][1])))
            else:
                self._emit(self._encode_data_proc('cmp', rd=0, rn=rn, s=True,
                                                  operand2_imm=self._parse_imm(ops[1][1])))

        elif mnemonic == 'mul':
            self._emit(self._encode_mul(
                rd=self._reg(ops[0][1]),
                rm=self._reg(ops[1][1]),
                rs=self._reg(ops[2][1]),
            ))

        elif mnemonic == 'ldr':
            rd = self._reg(ops[0][1])
            if ops[1] == ('PUNCTUATION', '='):
                # Pseudo-instruction: ldr Rd, =imm32
                # Expands to MOVW (lower 16 bits) followed by MOVT (upper 16 bits).
                # MOVT is always emitted to keep the size consistent with the 8 bytes
                # reserved by _first_pass (even when hi16 == 0 the size must match).
                imm32 = self._parse_imm(ops[2][1])
                self._emit(self._encode_movw(rd,  imm32        & 0xFFFF))
                self._emit(self._encode_movt(rd, (imm32 >> 16) & 0xFFFF))
            elif ops[1] == ('PUNCTUATION', '['):
                # ldr Rd, [Rn]          — no offset
                # ldr Rd, [Rn, #offset] — immediate offset
                rn     = self._reg(ops[2][1])
                offset = self._parse_imm(ops[4][1]) if len(ops) > 4 and ops[4][0] == 'IMMEDIATE' else 0
                self._emit(self._encode_ldr_str(load=True, rd=rd, rn=rn, imm_offset=offset))
            else:
                raise ValueError(f"Unsupported LDR addressing mode: {ops}")

        elif mnemonic == 'str':
            # str Rd, [Rn]          — no offset
            # str Rd, [Rn, #offset] — immediate offset
            # ops[1] is '['; ops[2] is Rn; ops[3] is ']'
            rd     = self._reg(ops[0][1])
            rn     = self._reg(ops[2][1])
            offset = self._parse_imm(ops[4][1]) if len(ops) > 4 and ops[4][0] == 'IMMEDIATE' else 0
            self._emit(self._encode_ldr_str(load=False, rd=rd, rn=rn, imm_offset=offset))

        elif mnemonic in ('b', 'bl'):
            # b  label — unconditional branch
            # bl label — branch-with-link (call; return address saved in LR)
            label        = ops[0][1]
            instr_offset = len(self.output)
            if label in self.labels:
                # Backward or already-seen reference — resolve immediately.
                # The ARM PC is 8 bytes (2 words) ahead during execution.
                word_offset = (self.labels[label] - (instr_offset + 8)) >> 2
                self._emit(self._encode_branch(word_offset, link=(mnemonic == 'bl')))
            else:
                # Forward reference — emit a placeholder and record the patch site.
                self.patches.append((instr_offset, label, mnemonic))
                self._emit(0x00000000)

        elif mnemonic == 'bx':
            # bx Rm — branch and exchange; typically 'bx lr' to return from a function
            self._emit(self._encode_bx(self._reg(ops[0][1])))

        elif mnemonic in ('push', 'pop'):
            # Build a 16-bit register bitmask from the register list tokens
            reg_mask = 0
            for tok_type, tok_val in ops:
                if tok_type == 'REGISTER':
                    reg_mask |= (1 << self._reg(tok_val))
            if mnemonic == 'push':
                self._emit(self._encode_push(reg_mask))
            else:
                self._emit(self._encode_pop(reg_mask))

        elif mnemonic == 'div':
            # SDIV requires the optional integer-divide extension (not in base ARMv7-A)
            raise NotImplementedError(
                "DIV maps to SDIV, which requires the optional integer-divide extension "
                "and is not available on all ARMv7-A cores."
            )

        else:
            raise ValueError(f"Unknown mnemonic: {mnemonic!r}")

    def _apply_patches(self):
        """
        Resolve forward branch references once all labels are known.
        Each placeholder word in self.output is overwritten with the correct
        branch instruction now that the target address is available.
        """
        for instr_offset, label, mnemonic in self.patches:
            if label not in self.labels:
                raise ValueError(f"Undefined label: {label!r}")
            # ARM PC is 8 bytes ahead at branch execution time
            word_offset = (self.labels[label] - (instr_offset + 8)) >> 2
            word = self._encode_branch(word_offset, link=(mnemonic == 'bl'))
            self.output[instr_offset:instr_offset + 4] = word.to_bytes(4, 'little')

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def encode(self):
        """
        Encode the full token stream into ARM machine code.

        Three-step strategy:
          1. _first_pass   — walk tokens, record each label's byte offset
          2. _second_pass  — emit instructions, leaving forward branches as 0x00000000
          3. _apply_patches — overwrite placeholders with resolved branch words

        Returns bytes in little-endian order, ready to write to a binary.
        """
        self._first_pass()
        self._second_pass()
        self._apply_patches()
        return bytes(self.output)


def main():
    #test_tokenizer()

    filepath = "hello.s"
    with open(filepath, 'r', encoding='utf-8') as f:
        code = f.read()

    tokenizer = Tokenizer(code)
    tokens = tokenizer.tokenize()
    #tokenizer.pretty_print_tokens()

    encoder = Encoder(tokens)
    machine_code = encoder.encode()
    print(f"Encoded machine code:\n{machine_code.hex()}")



if __name__ == "__main__":
    main()
