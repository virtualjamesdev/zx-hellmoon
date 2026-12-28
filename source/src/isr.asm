; Interrupt handler (IM 2, I = 0BEh, table of 257 x 0BFh at BE00).
; SP can be anywhere when it is called: normal stack, display list, or the middle of a texture that a scaler is
; reading with POP BC.  In the last case the CPU has just overwritten the pair below SP with the return address.
; That pair is exactly what BC holds, so PUSH BC repairs it.  Elsewhere the two bytes below SP are free.
        org 0BFBFh
ISR:
        ld (ISRHL+1),hl
        pop hl
        ld (ISRRET+1),hl
        ld (ISRSP+1),sp
        push bc
        ld sp,ISTACK
        push af
        call TICK
        pop af
ISRSP:  ld sp,0
ISRHL:  ld hl,0
        ei
ISRRET: jp 0
