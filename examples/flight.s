@ Lintas Awan, a BIOS-free ARM7TDMI cartridge for SolZ.
@ Pass through six gates in order. L/R or up/down changes altitude.
@ A/right advances, B/left steps back and Start resets.
.syntax unified
.arm
.section .text
.global _start
_start:
    b boot
    .org 0xa0
    .ascii "LINTAS AWAN "
    .ascii "SLZASZ"
    .byte 0x96
    .org 0xc0

@ r8 IO, r9 gates passed, r10 lane, r11 held keys, r12 VRAM.
boot:
    mov r8, #0x04000000
    mov r12, #0x06000000
    mov r11, #0
    mov r0, #0x80
    strh r0, [r8, #0x84]      @ PSG on
    ldr r0, =0x2277
    strh r0, [r8, #0x80]      @ pulse 2, both speakers
    mov r0, #2
    strh r0, [r8, #0x82]
    ldr r0, =0x403             @ bitmap mode 3, BG2
    strh r0, [r8]
reset:
    mov r9, #0
    mov r10, #1
    b redraw

frame:
    ldrh r0, [r8, #6]
    cmp r0, #160
    bhs frame
vblank:
    ldrh r0, [r8, #6]
    cmp r0, #160
    blo vblank
    add r0, r8, #0x130
    ldrh r0, [r0]              @ active-low KEYINPUT
    eor r0, r0, #0xff
    eor r0, r0, #0x300
    bic r1, r0, r11
    mov r11, r0
    tst r1, #8
    bne reset
    cmp r9, #6
    beq frame
    tst r1, #0x240             @ up or L
    bne rise
    tst r1, #0x180             @ down or R
    bne dive
    tst r1, #0x22              @ left or B
    bne back
    tst r1, #0x11              @ right or A
    beq frame
    ldr r2, =route
    ldrb r3, [r2, r9]
    cmp r3, r10
    addeq r9, r9, #1
    ldreq r1, =0xc761          @ short chirp for a gate
    ldrne r1, =0xc446          @ lower buzz at the wrong altitude
    ldr r0, =0x919b
    strh r0, [r8, #0x68]
    strh r1, [r8, #0x6c]
    b redraw
rise:
    cmp r10, #0
    subne r10, r10, #1
    b redraw
dive:
    cmp r10, #2
    addne r10, r10, #1
    b redraw
back:
    cmp r9, #0
    subne r9, r9, #1

@ Redraw only on an input edge. DMA3 copies the 240 x 160 RGB555 backdrop.
redraw:
    add r0, r8, #0xd4
    ldr r1, =sky
    str r1, [r0]
    str r12, [r0, #4]
    ldr r1, =0x84004b00
    str r1, [r0, #8]
    nop
    nop
    mov r7, #0
gates:
    cmp r7, r9
    blo passed
    ldreq r0, =gold
    ldrne r0, =ring
    mov r1, r7, lsl #5
    add r1, r1, #48
    ldr r2, =route
    ldrb r2, [r2, r7]
    add r2, r2, r2, lsl #4
    mov r2, r2, lsl #1
    add r2, r2, #35
    bl draw
    b next
passed:
    ldr r0, =token
    mov r1, #11
    mul r1, r7, r1
    add r1, r1, #162
    mov r2, #8
    bl draw
next:
    add r7, r7, #1
    cmp r7, #6
    blo gates
    ldr r0, =plane
    mov r1, r9, lsl #5
    add r1, r1, #7
    add r2, r10, r10, lsl #4
    mov r2, r2, lsl #1
    add r2, r2, #34
    bl draw
    cmp r9, #6
    bne frame
    ldr r0, =banner
    mov r1, #88
    mov r2, #134
    bl draw
    b frame

@ Draw sprite at (r1, r2). First two halfwords are width and height.
@ Skip transparent pixels. No stack or interrupt handlers are needed.
draw:
    rsb r2, r2, r2, lsl #4
    add r1, r1, r2, lsl #4
    add r1, r12, r1, lsl #1
    ldrh r3, [r0], #2
    ldrh r4, [r0], #2
row:
    mov r5, r3
pixel:
    ldrh r6, [r0], #2
    cmp r6, #0
    strhne r6, [r1]
    add r1, r1, #2
    subs r5, r5, #1
    bne pixel
    sub r1, r1, r3, lsl #1
    add r1, r1, #480
    subs r4, r4, #1
    bne row
    bx lr
    .ltorg
route:  .byte 1, 0, 1, 2, 2, 1
    .balign 4
sky:    .incbin "sky.bin"
plane:  .incbin "plane.bin"
ring:   .incbin "ring.bin"
gold:   .incbin "gold.bin"
token:  .incbin "token.bin"
banner: .incbin "banner.bin"
