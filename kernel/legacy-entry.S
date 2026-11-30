/* SPDX-License-Identifier: MIT
 *
 * Legacy RK3399 U-Boot jumps to 0x00280000 (old text_offset 0x80000).
 * Modern arm64 Image has text_offset=0 and requires 2 MiB alignment.
 * Copy the unmodified Image to 0x02000000 and enter with x0=original FDT.
 * This is a standalone boot payload, not a modification to U-Boot or Linux.
 */
.section .text, "ax"
.global _start
.include "shim-config.inc"
_start:
	b	.Lentry
	.long	0
	.quad	0x80000
	.quad	KERNEL_EFFECTIVE_SIZE + 4096
	.quad	0xa
	.quad	0
	.quad	0
	.quad	0
	.ascii	"ARM\x64"
	.long	0
.Lentry:
	/* Firmware must already satisfy Linux's MMU-off arm64 entry contract. */
	mov	x20, x0
	/*
	 * Last page of the original reserved pmsg log buffer, not normal RAM.
	 * Leaves a trace even if USB and the mainline ramoops driver never start.
	 */
	mov	x15, #0x001f0000
	add	x15, x15, #0xf000
	ldr	x16, .Lsignature
	str	x16, [x15]
	mov	x16, #1
	str	x16, [x15, #8]
	str	x0, [x15, #16]
	dc	cvac, x15
	dsb	sy
	adr	x4, .Lpayload
	ldr	x5, .Ldestination
	mov	x10, x5
	ldr	x6, .Lcopy_size
.Lcopy:
	ldp	x8, x9, [x4], #16
	stp	x8, x9, [x5], #16
	subs	x6, x6, #16
	b.ne	.Lcopy
	mov	x16, #2
	str	x16, [x15, #8]
	dc	cvac, x15
	dsb	sy
	/* Make relocated instructions visible to instruction fetch at PoC. */
	mrs	x11, ctr_el0
	ubfx	x11, x11, #16, #4
	mov	x12, #4
	lsl	x12, x12, x11
	sub	x14, x12, #1
	bic	x13, x10, x14
.Lclean:
	dc	cvac, x13
	add	x13, x13, x12
	cmp	x13, x5
	b.lo	.Lclean
	dsb	sy
	ic	iallu
	dsb	sy
	isb
	mov	x0, x20
	mov	x1, xzr
	mov	x2, xzr
	mov	x3, xzr
	mov	x16, #3
	str	x16, [x15, #8]
	dc	cvac, x15
	dsb	sy
	br	x10
.balign 8
.Lsignature:
	.ascii	"M10SHIM\0"
.Lcopy_size:
	.quad	KERNEL_COPY_SIZE
.Ldestination:
	.quad	KERNEL_DESTINATION
.balign 4096
.Lpayload:
	.incbin	"Image.padded"
