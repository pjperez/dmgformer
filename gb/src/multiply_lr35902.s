; Exact signed int8 x int16 -> int32 multiplication specialized for LR35902.
; GBDK ABI: weight in A, activation in DE, result in DEBC.
; Two unrolled unsigned 8x8 products replace SDCC's stack-heavy 32-bit loop.

        .module multiply_lr35902
        .area   _CODE
        .globl  _macmul_lr35902

_macmul_lr35902::
        ld      c,#0x00        ; sign parity
        bit     7,a
        jr      z,1$
        inc     c
        cpl
        inc     a              ; |weight|
1$:
        ld      b,a
        bit     7,d
        jr      z,2$
        ld      a,c
        xor     a,#0x01
        ld      c,a
        xor     a,a            ; DE = -DE = |activation|
        sub     a,e
        ld      e,a
        ld      a,#0x00        ; preserve borrow from low byte
        sbc     a,d
        ld      d,a
2$:
        push    bc             ; weight magnitude + result sign
        push    de             ; activation magnitude
        ld      c,e            ; low-byte product
        call    mul8_unsigned
        pop     de             ; restore activation
        pop     bc             ; restore weight/sign
        push    hl             ; save low-byte product
        push    bc             ; preserve sign across second multiply
        ld      c,d            ; high-byte product
        call    mul8_unsigned
        pop     bc             ; C = sign
        pop     de             ; DE = low-byte product
        ld      a,c
        push    af

        ; DE + (HL << 8), returned little-endian in DEBC.
        ld      c,e
        ld      a,d
        add     a,l
        ld      b,a
        ld      a,h
        adc     a,#0x00
        ld      e,a
        ld      d,#0x00

        pop     af
        or      a,a
        ret     z
        xor     a,a            ; negate 32-bit DEBC
        sub     a,c
        ld      c,a
        ld      a,#0x00
        sbc     a,b
        ld      b,a
        ld      a,#0x00
        sbc     a,e
        ld      e,a
        ld      a,#0x00
        sbc     a,d
        ld      d,a
        ret

; B * C -> HL, unsigned, fixed 8-bit unrolled shift/add.
mul8_unsigned:
        ld      e,c
        ld      d,#0x00
        ld      hl,#0x0000
        bit     0,b
        jr      z,10$
        add     hl,de
10$:    sla     e
        rl      d
        bit     1,b
        jr      z,11$
        add     hl,de
11$:    sla     e
        rl      d
        bit     2,b
        jr      z,12$
        add     hl,de
12$:    sla     e
        rl      d
        bit     3,b
        jr      z,13$
        add     hl,de
13$:    sla     e
        rl      d
        bit     4,b
        jr      z,14$
        add     hl,de
14$:    sla     e
        rl      d
        bit     5,b
        jr      z,15$
        add     hl,de
15$:    sla     e
        rl      d
        bit     6,b
        jr      z,16$
        add     hl,de
16$:    sla     e
        rl      d
        bit     7,b
        ret     z
        add     hl,de
        ret
