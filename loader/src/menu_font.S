// The letters of menu_font.c: Barlow, SIL Open Font License 1.1, loader/assets/Barlow-OFL.txt.
.section .rdata,"dr"
.globl menu_font_regular
.globl menu_font_strong
.p2align 4
menu_font_regular:
    .incbin "Barlow-Regular.ttf"
.p2align 4
menu_font_strong:
    .incbin "Barlow-SemiBold.ttf"
