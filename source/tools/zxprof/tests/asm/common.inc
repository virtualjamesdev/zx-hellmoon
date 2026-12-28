; Start-up shared by all timing tests.  Labels beginning with "mark" are the
; checkpoints.  The placement comes from run_tests.py through pasmo --equ:
;   CODE   where the program runs       BANK   RAM bank paged in at C000h
;   DATA   8K the test may overwrite    STACK  initial SP
;   OTHER  3K with the opposite kind of contention as DATA
;   VEC    page of the IM 2 vector
; The I register is set too: its page is on the bus in some internal T-states.
        org CODE
        di
        ld sp,STACK
        ld bc,7ffdh
        ld a,BANK+10h
        out (c),a
