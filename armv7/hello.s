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