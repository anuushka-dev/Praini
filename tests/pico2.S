# Independent RV32I reference for the stock examples/pico2.prain.
.option norvc
.option norelax
.text
.global praini_pulse
.macro phase offset, hold
    li t0, 0xd0000000
    li t1, 0x02000004
    sw t1, \offset(t0)
    fence iorw,iorw
    li a0, \hold
    jalr s0
    li t0, 0xd0000000
    lw t2, 4(t0)
    srli t2, t2, 3
    andi t2, t2, 1
    sw t2, 0(s1)
    addi s1, s1, 4
.endm
praini_pulse:
    addi sp, sp, -16
    sw ra, 12(sp)
    sw s0, 8(sp)
    sw s1, 4(sp)
    sw s2, 0(sp)
    mv s0, a0
    mv s1, a1
    phase 0x20, 20
    li s2, 3
repeat:
    phase 0x18, 250
    phase 0x20, 250
    addi s2, s2, -1
    bnez s2, repeat
    li a0, 7
    lw ra, 12(sp)
    lw s0, 8(sp)
    lw s1, 4(sp)
    lw s2, 0(sp)
    addi sp, sp, 16
    ret
