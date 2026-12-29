# Kargo Bulan · original real-mode DOS game, GNU as --32, link at 0x100.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cld
    mov ax, 0x13
    int 0x10
    xor ax, ax
    int 0x33
    push 0xa000
    pop es
restart:
    mov byte ptr [stage], 0
load:
    mov word ptr [previous], 0
    movzx ax, byte ptr [stage]
    imul ax, ax, 70
    add ax, offset boards
    mov [base], ax
    mov si, ax
    xor bx, bx
scan:
    lodsb
    cmp al, 'R'
    jne 1f
    mov [robot], bx
1:  cmp al, 'C'
    jne 2f
    mov [cargo], bx
2:  inc bx
    cmp bx, 70
    jb scan
draw:
    xor di, di
    mov cx, 32000
    mov ax, 0x0101
    rep stosw
    mov al, [stage]
    add al, '1'
    mov [digit], al
    mov si, offset title
    mov dx, 0x0103
    call text
    xor bx, bx
cell:
    mov ax, bx
    mov dl, 10
    div dl
    movzx di, al
    imul di, di, 7680
    movzx ax, ah
    shl ax, 5
    add di, ax
    add di, 22*320+4
    mov si, [base]
    mov al, [si+bx]
    mov si, offset floor
    cmp al, '#'
    jne 1f
    mov si, offset rock
1:  cmp al, '*'
    jne 2f
    mov si, offset pad
2:  cmp bx, [robot]
    jne 3f
    mov si, offset rover
3:  cmp bx, [cargo]
    jne 4f
    mov si, offset box
4:  call sprite
    inc bx
    cmp bx, 70
    jb cell
key:
    mov ah, 1
    int 0x16
    jz mouse
    xor ah, ah
    int 0x16
    cmp al, 27
    je undo
    cmp al, 32
    je load
    mov dx, -10
    cmp ah, 72
    je move
    mov dx, 10
    cmp ah, 80
    je move
    mov dx, -1
    cmp ah, 75
    je move
    mov dx, 1
    cmp ah, 77
    jne key
    jmp move

# INT 33h function 5 retains even a quick tap between two polls.
# In mode 13h the mouse reports x in 640 units, y in 200.
mouse:
    mov ax, 5
    mov bx, 1
    int 0x33
    test bx, bx
    jnz undo
    mov ax, 5
    xor bx, bx
    int 0x33
    test bx, bx
    jnz click
    hlt
    jmp key
click:
    sub dx, 22
    cmp dx, 168
    jae key
    shr cx, 6
    mov ax, dx
    mov bl, 24
    div bl
    mov bl, 10
    mul bl
    add ax, cx
    sub ax, [robot]
    mov dx, ax
    cmp dx, 1
    je move
    cmp dx, -1
    je move
    cmp dx, 10
    je move
    cmp dx, -10
    jne key
move:
    mov si, [base]
    mov bx, [robot]
    add bx, dx
    cmp byte ptr [si+bx], '#'
    je key
    mov cx, [cargo]
    cmp bx, [cargo]
    jne walk
    add bx, dx
    cmp byte ptr [si+bx], '#'
    je key
    mov [cargo], bx
    cmp byte ptr [si+bx], '*'
    je delivered
walk:
    mov ax, [robot]
    mov [previous], ax
    mov [oldcargo], cx
    add [robot], dx
    jmp draw
undo:
    mov ax, [previous]
    test ax, ax
    jz key
    mov [robot], ax
    mov ax, [oldcargo]
    mov [cargo], ax
    mov word ptr [previous], 0
    jmp draw
delivered:
    inc byte ptr [stage]
    cmp byte ptr [stage], 3
    jb load
    xor di, di
    mov cx, 32000
    mov ax, 0x0202
    rep stosw
    mov si, offset win
    mov dx, 0x0a0a
    call text
    mov si, offset replay
    mov dx, 0x0e09
    call text
again:
    mov ax, 5
    xor bx, bx
    int 0x33
    test bx, bx
    jnz restart
    mov ah, 1
    int 0x16
    jnz 1f
    hlt
    jmp again
1:
    xor ah, ah
    int 0x16
    cmp al, 13
    je restart
    jmp again

# BIOS teletype at DH,DL.
text:
    pusha
    xor bx, bx
    mov ah, 2
    int 0x10
1:  lodsb
    test al, al
    jz 2f
    mov bx, 15
    mov ah, 14
    int 0x10
    jmp 1b
2:  popa
    ret

# Paint an 8x8 sprite with three VGA pixels per source pixel on each axis.
sprite:
    pusha
    mov bp, 8
row:
    mov dx, 3
repeat:
    mov cx, 8
pixel:
    lodsb
    sub al, '0'
    stosb
    stosb
    stosb
    loop pixel
    add di, 296
    sub si, 8
    dec dx
    jnz repeat
    add si, 8
    dec bp
    jnz row
    popa
    ret

title: .ascii "KARGO BULAN             MISI "
digit: .asciz "1/3"
win: .asciz "SEMUA KARGO TIBA!"
replay: .asciz "ENTER UNTUK MAIN LAGI"
stage: .byte 0
base: .word 0
cargo: .word 0
robot: .word 0
previous: .word 0
oldcargo: .word 0
boards:
    .ascii "##########","#........#","#...##...#","#.R.C..*.#","#.#...#..#","#........#","##########"
    .ascii "##########","#...##...#","#......*.#","#...#....#","#..C..##.#","#..R.....#","##########"
    .ascii "##########","#..#.....#","#.*....#.#","#.#....#.#","#.....CR.#","#........#","##########"

# Palette digits use ASCII offsets from '0' (e.g. '?' = white).
floor:
    .ascii "11111111","11111111","11111111","11199111","11199111","11111111","11111111","11111111"
rock:
    .ascii "11888811","18777881","87788778","87788778","88777788","88878888","18888881","11888811"
pad:
    .ascii "111::111","11:11:11","1:1111:1",":11::11:",":11::11:","1:1111:1","11:11:11","111::111"
box:
    .ascii "66666666","6>>>>>>6","6>6666>6","6>6>>6>6","6>6>>6>6","6>6666>6","6>>>>>>6","66666666"
rover:
    .ascii "1111<111","1111?111","1??????1","1?0000?1","1?;00;?1","1??????1","10;;;;01","10011001"
