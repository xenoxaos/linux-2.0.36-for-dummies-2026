.section .text
.global _start

_start:
    mov $4, %eax
    mov $1, %ebx
    mov $message, %ecx
    mov $message_len, %edx
    int $0x80

loop:
    mov $29, %eax
    int $0x80
    jmp loop

.section .rodata
message:
    .ascii "\nHello from Linux 2.0.36 userspace!\n"
    .ascii "Compiled in 2026. Running a kernel from 1998.\n\n"
.set message_len, . - message
