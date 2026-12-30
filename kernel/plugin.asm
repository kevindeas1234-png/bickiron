; ANVIL/BICKIRON - M34 route A1a: a program that is not the kernel.
;
; This is assembled to a FLAT BINARY and placed on the disk at a reserved LBA. The kernel
; reads it through the block layer, checks it, and (A1b) calls it. It is deliberately tiny:
; the point of A1a is that the image travels from the medium and arrives intact, not that it
; does anything clever.
;
; The contract, so far (A3 will write it down properly and version it):
;
;   plugin_entry(eax = pointer to a call table of dwords)
;       table[0] = void cell(u32 row, u32 col, char ch, u32 attr)   cdecl
;       ...
;   returns with `ret`; the kernel carries on afterwards.
;
; It draws one word at a fixed cell and returns. Nothing else: no ports, no memory of its
; own, no assumptions about where it was placed beyond the org below.

[BITS 32]
org 0x20000

plugin_entry:
    push ebx
    push esi
    push ecx
    push edx

    mov ebx, eax                    ; the call table
    mov esi, plugin_text
    mov ecx, 2                      ; starting column
    mov edx, 45                     ; row, near the bottom of a 48-row screen

.next:
    movzx eax, byte [esi]
    test al, al
    jz .done
    push dword 0x0F                 ; attr: white on black
    push eax                        ; ch
    push ecx                        ; col
    push edx                        ; row
    call dword [ebx]                ; table[0] = cell()
    add esp, 16
    inc ecx
    inc esi
    jmp .next

.done:
    pop edx
    pop ecx
    pop esi
    pop ebx
    ret

plugin_text:
    db 'A PLUGIN RAN', 0

times 512 - ($ - $$) db 0           ; one sector exactly; mkdisk places it whole
