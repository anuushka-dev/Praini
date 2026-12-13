# Independent RV32I reference for examples/gpio.prain.
.option norvc
.text
.global _start
_start:
    lui   t0,0x10012
    .irp offset,8,56,64,12
        lw   t2,\offset(t0)
        andi t2,t2,-33
        sw   t2,\offset(t0)
        fence iorw,iorw
    .endr
    lw    t2,8(t0)
    ori   t2,t2,32
    sw    t2,8(t0)
    fence iorw,iorw
    addi  s1,zero,3
pulse:
    lw    t2,12(t0)
    ori   t2,t2,32
    sw    t2,12(t0)
    fence iorw,iorw
    addi  s0,zero,10
high_delay:
    addi  s0,s0,-1
    bne   s0,zero,high_delay
    lw    t2,12(t0)
    andi  t2,t2,-33
    sw    t2,12(t0)
    fence iorw,iorw
    addi  s0,zero,10
low_delay:
    addi  s0,s0,-1
    bne   s0,zero,low_delay
    addi  s1,s1,-1
    bne   s1,zero,pulse
idle:
    jal   zero,idle
