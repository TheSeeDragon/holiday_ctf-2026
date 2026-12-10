# Ghosts of Cyber: Reverse Engineering Challenges

By Pte Raies. My full solutions are in `WRITEUPS.md`.

## Quick install

Every player workstation is a Kali. One command installs everything players need:

```sh
sudo apt update && sudo apt install -y ghidra radare2 python3 libsdl2-2.0-0 libpulse0 dosbox qemu-user wabt
```

The Kali `ghidra` package pulls in the JDK it needs, nothing else to set up.

## Overview

I made six reverse engineering challenges, two per ghost, all around the same story: Ebenezer Scrooge protected his secrets with the technology of each era. Every challenge is a file to download. None of them needs a server, a VM import or network access.

| # | Ghost | Title | Difficulty | Player receives | Flag |
| --- | --- | --- | --- | --- | --- |
| 1 | Past | Marley's Floppy | Low | `MARLEY.COM` (DOS, x86 16-bit) | `Flag{m4rl3ys_ch41ns_w3r3_f0rg3d_1n_16b1t}` |
| 2 | Past | Fezziwig's Ballroom | Medium | `FEZZIWIG.ch8` (CHIP-8 ROM) + `yabchip8-v1.0.0-linux-x86_64.tar.gz` (my YABCHIP8 emulator, with a disassembler) | `Flag{d4nc3_w1th_b3ll3}` |
| 3 | Present | Cratchit's Payroll | Low | `cratchit_payroll` (Go, Linux x86-64) | `Flag{b0b_cr4tch1t_d3s3rv3s_4_r41s3}` |
| 4 | Present | Scrooge's Ledger VM | High | `scrooges_ledger` (Linux x86-64) | `Flag{b4h_humbug_1s_jus7_4n_0pc0d3}` |
| 5 | Yet to Come | Tiny Tim's Prognosis | Medium | `tiny_tim` (Linux RISC-V 64) | `Flag{t1ny_t1ms_futur3_runs_0n_r1sc_v}` |
| 6 | Yet to Come | The Tombstone | Insane | `tombstone.html` (WebAssembly inside) | `Flag{th3_futur3_1s_wr1773n_1n_w4sm}` |

All six are in the **Reverse Engineering** category. They are independent, so no flag is needed to start another challenge. Challenges 4 and 6 use the same virtual machine design: doing 4 first makes 6 easier, but it's not required.

### What players need

**Player workstation (Kali):**

- A disassembler/decompiler: Ghidra (the Kali package installs the JDK it needs) and/or radare2. Ghidra handles x86-16, x86-64, RISC-V and Go out of the box. WebAssembly and CHIP-8 need community extensions (see the challenge sections).
- Python 3 for solve scripts.
- A recent web browser (challenge 6).
- **Not standard, needs to be installed (optional):** DOSBox (to run challenge 1), `qemu-user` / `qemu-riscv64` (to run challenge 5), WABT (`wasm2wat`, `wasm-decompile`) for challenge 6. Every challenge can be solved with static analysis only, so these just make it more fun.

**Not standard, needs to be installed (given with challenge 2):** **YABCHIP8**, my own CHIP-8 emulator, which has a disassembler built in. It ships as `yabchip8-v1.0.0-linux-x86_64.tar.gz` (release v1.0.0 of github.com/yraiesets/yabchip8: binary, player README, test ROMs). It's a Linux x86-64 program using SDL2, so the player workstation needs the SDL2 runtime (`libSDL2-2.0.so.0`, package `libsdl2` / `libsdl2-2.0-0`), the PulseAudio client library (`libpulse`), glibc 2.34 or newer (any current Kali is fine) and a graphical session (X11 or Wayland). Nothing else to install for the disassembler.

## 1. Ghost of Cyber Past: Marley's Floppy

| Field | Value |
| --- | --- |
| Category | Reverse Engineering |
| Difficulty | Low |
| Flag | `Flag{m4rl3ys_ch41ns_w3r3_f0rg3d_1n_16b1t}` |
| Player file | `MARLEY.COM` (416 bytes, MS-DOS executable, x86 real mode) |

**Challenge text (shown to players):**

> A floppy disk was found among the belongings of Jacob Marley, deceased 1836. It holds the old accounts program of Scrooge & Marley. The registration code is lost, but Marley forged his chains link by link, and so did his code. Find the registration code. It is the flag.

### Setup

Upload `MARLEY.COM`, that's all.

### Solve walkthrough

1. `strings` shows the banner and two messages, not the flag. There's no header because it's a `.COM`, loaded at offset `0x100`.
2. Open it as raw x86 16-bit (Ghidra: language `x86:LE:16:Real Mode`, base address `0x100`; radare2: `r2 -a x86 -b 16 -m 0x100 MARLEY.COM`).
3. The code prints the banner (`int 21h`, AH=09h), reads a line (AH=0Ah, buffer = max length, count, characters) and checks that the count is `0x29` (41).
4. A loop over the input computes `(c XOR 0x4D) + i` and XORs it with a 41-byte table placed right after the last message. Differences are ORed into BL, so there's no early exit.
5. Invert it: `c = (enc[i] - i) mod 256 XOR 0x4D`. In DOSBox, the right code prints the success message.

```python
com = open("MARLEY.COM", "rb").read()
start = com.index(b"DENIED.\r\n$") + 10
print("".join(chr(((b - i) & 0xff) ^ 0x4D) for i, b in enumerate(com[start:start + 41])))
```

### How I tested it

I ran the `.COM` in a small 16-bit emulator I wrote with Unicorn (`test/dosrun.py`, it handles `int 21h` services 09h, 0Ah and 4Ch). The right code prints "The chains fall away". A wrong character, an extra character and an empty input all print "ACCESS DENIED". The flag doesn't show up in `strings`.

## 2. Ghost of Cyber Past: Fezziwig's Ballroom

| Field | Value |
| --- | --- |
| Category | Reverse Engineering |
| Difficulty | Medium |
| Flag | `Flag{d4nc3_w1th_b3ll3}` |
| Player files | `FEZZIWIG.ch8` (198 bytes, CHIP-8 ROM), `yabchip8-v1.0.0-linux-x86_64.tar.gz` (YABCHIP8, CHIP-8 emulator and disassembler) |

**Challenge text (shown to players):**

> Christmas Eve at old Fezziwig's warehouse, 1818. Young Ebenezer learned a dance there, step by step, on a machine older than any of you: a CHIP-8. The ROM waits for the right sequence of 32 dance steps on its hexadecimal keypad. Every two steps make one byte; read as ASCII, the steps spell the secret. Submit it as `Flag{secret}`.
>
> You are given the ROM (`FEZZIWIG.ch8`) and YABCHIP8, a CHIP-8 emulator with a built-in disassembler. Extract it (`tar xzf yabchip8-v1.0.0-linux-x86_64.tar.gz`), then from the `yabchip8` folder run `./yabchip8 /path/to/FEZZIWIG.ch8` and choose the EMULATOR or DISASSEMBLER mode in the main window. In DISASSEMBLER mode, `S` saves the listing next to the ROM as `FEZZIWIG.ch8.asm.txt`. YABCHIP8 needs SDL2 and libpulse (see the README in the archive). In the emulator, the CHIP-8 keypad maps to your keyboard as follows: `1 2 3 C` → `1 2 3 4`, `4 5 6 D` → `Q W E R`, `7 8 9 E` → `A S D F`, `A 0 B F` → `Z X C V`.

### Setup

Upload `FEZZIWIG.ch8` and `yabchip8-v1.0.0-linux-x86_64.tar.gz` (my emulator; the archive has the binary, a README for players and some test ROMs). YABCHIP8 is a Linux x86-64 SDL2 program: the workstation needs the SDL2 runtime (`libSDL2-2.0.so.0`), libpulse, glibc 2.34 or newer and a graphical session (X11 or Wayland). Players can also use any other CHIP-8 emulator if they prefer.

### Solve walkthrough

1. Identify the format: a CHIP-8 ROM is raw 2-byte big-endian instructions loaded at `0x200`. Disassemble it with YABCHIP8 (DISASSEMBLER mode in the main window; `S` saves the listing to `FEZZIWIG.ch8.asm.txt`), with radare2 (`r2 -a chip8 -m 0x200 FEZZIWIG.ch8`), with a Ghidra CHIP-8 extension, or by hand with a CHIP-8 reference. Only about 15 opcodes are used.
2. Main loop: two `FX0A` (wait for a key) per byte. `V1` is doubled four times (`8114` x4, so shifted left by 4) and ORed with `V2` to build a byte.
3. The byte is XORed with `V6` (`k`, starts at `0x18`), then `V5` (`i`) is added. `ANNN` + `F51E` + `F065` load `table[i]`, the difference is ORed into `VE`, then `k = t` and the loop goes on while `V5 != 0x10` (16 bytes).
4. At the end, `VE == 0` draws `OK` and plays the rhythm of Jingle Bells, otherwise it draws `NO` with a sad "wah wah". Everything after the table is only this music.
5. Invert: `b = ((table[i] - i) mod 256) XOR k`, then `k = table[i]`. The 16 bytes give `d4nc3_w1th_b3ll3`, and the key sequence is their hex digits (`6 4 3 4 6 E ...`).

### How I tested it

I wrote a small CHIP-8 interpreter for testing (`test/chip8run.py`). It feeds the key sequence and prints the final screen in ASCII. The right sequence draws `OK`, one wrong key draws `NO`, and with no input the ROM just waits on the dancer screen. The ROM reads exactly 32 keys, so extra presses are never read (on purpose). The secret isn't in the ROM. The interpreter also records the beeps: `OK` plays the 11 notes of the Jingle Bells chorus, `NO` plays the 4 notes of the wah wah.

I also ran the ROM in **YABCHIP8** under a virtual X display with simulated key presses (`test/yab_test.py`). The script starts `yabchip8 FEZZIWIG.ch8` and presses Enter in the menu, like a player would. The right 32-key sequence draws `OK`, the same sequence with the last key wrong draws `NO`, and with no input the dancer stays on screen. I got the same result with long presses (0.6 s) and very fast ones (30 ms), including the three `3` in a row. I also recorded YABCHIP8's sound output (SDL disk audio driver) and got the same beeps as in my interpreter. YABCHIP8 keyboard layout:

| CHIP-8 key | 1 | 2 | 3 | C | 4 | 5 | 6 | D | 7 | 8 | 9 | E | A | 0 | B | F |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Keyboard | 1 | 2 | 3 | 4 | Q | W | E | R | A | S | D | F | Z | X | C | V |

I also checked the whole player path with the release archive: the menu opens with `FEZZIWIG.ch8` selected, DISASSEMBLER mode lists the 99 lines of the ROM and `S` writes them to `FEZZIWIG.ch8.asm.txt` next to the ROM, Escape goes back to the menu, and EMULATOR mode with the right keys draws `OK`.

## 3. Ghost of Cyber Present: Cratchit's Payroll

| Field | Value |
| --- | --- |
| Category | Reverse Engineering |
| Difficulty | Low |
| Flag | `Flag{b0b_cr4tch1t_d3s3rv3s_4_r41s3}` |
| Player file | `cratchit_payroll` (1.4 MB, Go 1.24, static, stripped, Linux x86-64) |

**Challenge text (shown to players):**

> Christmas Eve, 1843. Bob Cratchit earns fifteen shillings a week, and Scrooge's modern payroll terminal decides who gets a raise. Find the raise authorisation code. Beware: Scrooge leaves notes for the auditors lying around.

### Setup

Upload `cratchit_payroll`.

### Solve walkthrough

1. `strings` shows `Flag{n0t_s0_f4st_y0u_c0v3t0us_0ld_s1nn3r}`. That one is a decoy: entering it prints "That note was left for the auditors".
2. Load it in Ghidra (its Go support gets most function names back even with `-s -w`) or use GoReSym. Go strings aren't NUL-terminated so they look glued together; follow the cross-references instead.
3. `main.main` reads a login and looks it up in a map: `scrooge` (wage 0) and `cratchit` (wage 15). Only someone with a wage above 0 can get a raise, so the login has to be `cratchit`.
4. `main.seal` transforms the code: `c XOR key[i % 17] XOR (i * 7)` with `key = "fifteen-shillings"`. The result is compared with `bytes.Equal` to a 35-byte global slice (`main.ledgerEntry`, in `.noptrdata`).
5. XOR is its own inverse, so applying `seal` to the stored slice gives the flag. Login `cratchit`, then the code: "Authorised. A merry Christmas, Bob!".

### How I tested it

Ran natively: `cratchit` + flag is accepted, `scrooge` + flag is refused, the decoy gets the decoy message, and a wrong character, an extra character, an empty code and an unknown login are all refused. The real flag isn't in the binary, only the decoy is.

## 4. Ghost of Cyber Present: Scrooge's Ledger VM

| Field | Value |
| --- | --- |
| Category | Reverse Engineering |
| Difficulty | High |
| Flag | `Flag{b4h_humbug_1s_jus7_4n_0pc0d3}` |
| Player file | `scrooges_ledger` (Linux x86-64 ELF, PIE, stripped) |

**Challenge text (shown to players):**

> Scrooge trusts no bank and no software he did not write himself. His ledger is guarded by a machine of his own invention, speaking a language only he knows. Bah, humbug! Find the ledger password.

### Setup

Upload `scrooges_ledger`.

### Design

The binary has a bytecode interpreter for an 8-bit machine I made up: 8 registers, 512 bytes of memory, 21 instructions. What I did to make it harder:

- **Encrypted, chained bytecode:** each byte is XORed with a position key and with the previous *encrypted* byte, so you can't decode one byte alone.
- **Dispatch through a 256-entry function-pointer table** instead of a `switch`, which decompiles worse.
- **Opcode aliases:** `MOVI`, `ADD` and `XOR` have three opcodes each, six other instructions have two.
- **Decoy instructions:** `NOT`, `SHR`, `SWAP`, `STORE`, `CALL` are implemented but never run.
- **S-box and variable rounds:** each character goes through `(k & 0x0F) + 1` rounds of `t = ROL8(SBOX[t ^ k] + i, 3)`, where `k` is the previous result. The number of rounds depends on earlier characters, so symbolic execution has to follow up to 16 paths per character.
- **No early exit:** errors are accumulated, so counting executed instructions doesn't reveal correct prefixes.

### Solve walkthrough

1. Recon: no flag in `strings`. `main` fills a 256-entry table of function pointers, copies two decrypted arrays into a global buffer (34 bytes at `mem+0x80`, 256 bytes at `mem+0x100`), then loops on `table[next()]()`.
2. `next()` reads `bytecode[pc] ^ key(pc, 0xbe) ^ bytecode[pc-1]`, with `key(p, s) = ((p * 0x3D + s) ^ (p >> 3)) & 0xFF`. The bytecode is 116 bytes.
3. Map every non-default table entry to its handler and name each handler from what it does (register-pair byte `a<<4|b`, immediates, 16-bit little-endian jumps). Some opcodes share a handler: those are aliases. Then write a disassembler.
4. The program reads the input (length in `r1`), sets `k = 0x25`, and for each of the 34 characters runs the S-box rounds above, compares with `expected[i]`, ORs the difference into `r7` and sets `k = t`. It prints `OK` only if `r7 == 0` and the length is 34.
5. `k` only depends on the *expected* values, which are known, so each character can be found on its own in at most 95 tries:

```python
k = 0x25
for i, want in enumerate(expected):
    c = next(c for c in range(0x20, 0x7f) if transform(c, k, i) == want)
    flag += chr(c); k = want
```

My full script (`solve/solve.py`) finds the data array by itself (it's the only place where the last 256 decrypted bytes form a permutation). I picked the S-box so the solution is unique: for a fixed `k`, the mapping from character to result is a bijection.

### How I tested it

Ran natively: the flag prints `OK`; a wrong character, an extra character, an empty line and a prefix print `NO`. The flag isn't in `strings`. I also ran the same angr attack that broke my first prototype in 12 seconds; results are in the Testing section.

## 5. Ghost of Cyber Yet to Come: Tiny Tim's Prognosis

| Field | Value |
| --- | --- |
| Category | Reverse Engineering |
| Difficulty | Medium |
| Flag | `Flag{t1ny_t1ms_futur3_runs_0n_r1sc_v}` |
| Player file | `tiny_tim` (2 KB, Linux RISC-V 64-bit ELF, static, no libc, stripped) |

**Challenge text (shown to players):**

> The Ghost of Christmas Yet to Come points at a machine of the future, built on an open processor architecture. Its screen shows the prognosis for Timothy Cratchit. Enter the future that should be, and Tiny Tim will live.

### Setup

Upload `tiny_tim`. To run it on x86, players need `qemu-riscv64` (package `qemu-user`). It's optional since the challenge can be solved statically.

### Solve walkthrough

1. `file` says RISC-V 64-bit static executable. Load it in Ghidra (language `RISCV:LE:64:RV64GC`) or radare2 (`-a riscv -b 64`). It's tiny: one entry point and one check function.
2. `_start` uses raw system calls with `ecall` (`a7` = 64 write, 63 read, 93 exit). There are no library names to help, so recognising the syscall numbers is part of the challenge.
3. The check function loops 37 times and also compares the input length with 37. A 64-bit state moves forward as a linear congruential generator: `s = s * 6364136223846793005 + 1442695040888963407`, starting from `0x7177184300001225` (the three 64-bit constants are loaded with `ld` from the data section).
4. For each character: `t = ((c ^ 0x5A) * 0x3B + 0x11 * i) mod 256` must equal `table[i] ^ (s >> 56)`, where `table` is 37 bytes in `.rodata`. Errors are ORed together (no early exit).
5. `0x3B` is odd, so it has an inverse modulo 256 (`0xF3`): `c = ((t - 0x11 * i) * 0xF3 mod 256) ^ 0x5A`.

### How I tested it

I ran the binary in a small RISC-V emulator I wrote with Unicorn (`test/rvrun.py`, handles read, write and exit). The flag prints "Tiny Tim will live"; a wrong character, an extra character and an empty input print "I see a vacant seat". The flag isn't in the binary.

## 6. Ghost of Cyber Yet to Come: The Tombstone

| Field | Value |
| --- | --- |
| Category | Reverse Engineering |
| Difficulty | Insane |
| Flag | `Flag{th3_futur3_1s_wr1773n_1n_w4sm}` |
| Player file | `tombstone.html` (10 KB, single page, WebAssembly module embedded in base64) |

**Challenge text (shown to players):**

> "Are these the shadows of the things that Will be, or are they shadows of things that May be, only?" The Ghost points to a neglected grave. Speak the words that change the future, and the name on the stone will fade.

### Setup

Upload `tombstone.html`. It opens straight from disk in any recent browser, no web server needed, because the WebAssembly module is inside the page.

### Design

The check runs the Scrooge's Ledger VM again, compiled to WebAssembly, with new opcode values, aliases and salts. I added one more protection: the initial key `k0` isn't in the bytecode anymore. The VM computes it at start-up as an FNV-1a hash of the encrypted bytecode, folded to 8 bits, so patching the bytecode silently breaks the check. The JavaScript also has a decoy, `__debugEpitaph()`, which compares against a fake flag in base64. The page never calls it.

### Solve walkthrough

1. Read the page source: the JavaScript decodes `WASM_B64`, writes the input into the buffer returned by `epitaph_buffer()`, calls `read_epitaph(len)` and checks if the output starts with `OK`. The decoy decodes to `Flag{y0u_c4nn0t_ch4ng3_th3_futur3_1n_js}`, which the page rejects.
2. Extract the module (base64-decode `WASM_B64`) and decompile it with `wasm2wat` / `wasm-decompile` (WABT) or Ghidra with a WebAssembly extension. The browser dev tools can also step through it.
3. `read_epitaph` fills a 256-entry function table, decrypts 35 + 256 bytes from the data segment into VM memory, hashes the 113-byte bytecode (FNV-1a: `0x811C9DC5`, `0x01000193`), puts the folded hash in register 2, then loops `call_indirect` on decoded opcodes.
4. Recognise the machine from challenge 4: chained bytecode decryption, aliases, S-box rounds. Rebuild the opcode map and disassemble (salts `0xd4` for code and `0x2b` for data, arrays at memory addresses `0x530` and `0x400`).
5. Compute `k0 = fnv8(bytecode)` and invert character by character like in challenge 4. Shortcut: `k0` only has 256 possible values, so trying them all and keeping the one that gives `Flag{...}` works too.

### How I tested it

I ran the module in Node.js (`test/check.mjs`) and the full page in headless Chromium with Playwright (`test/browser_test.py`). The flag changes the epitaph to "The future has changed"; the decoy, a wrong character, an extra character and an empty input leave "The name remains". The flag isn't in the page or in the decoded module.

## Testing

Everything passed on my last run. Each of my solve scripts only uses the file given to players.

| Check | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- |
| Solution recovers the flag from the player file | Pass | Pass | Pass | Pass | Pass | Pass |
| Recovered flag is accepted by the challenge | Pass | Pass | Pass | Pass | Pass | Pass |
| One wrong character is refused | Pass | Pass | Pass | Pass | Pass | Pass |
| Input one character too long is refused | Pass | n/a (reads exactly 32 keys) | Pass | Pass | Pass | Pass |
| Empty input is refused | Pass | Pass | Pass | Pass | Pass | Pass |
| Flag absent in clear from player files | Pass | Pass | Pass | Pass | Pass | Pass |
| Execution environment | Unicorn 16-bit + DOS services | My CHIP-8 test interpreter and YABCHIP8 | Native | Native | Unicorn RISC-V + Linux syscalls | Node.js and headless Chromium |

Extra checks: challenge 3 refuses the decoy flag and the `scrooge` login; challenge 6 refuses the JavaScript decoy in the real page.

**Automated solving (challenge 4).** angr solved my first prototype of the VM in 12 seconds without understanding anything about it. I ran the same angr script, adapted to the new binary (custom `strcspn` model, 34 symbolic printable characters, find `OK` / avoid `NO`), for 20 minutes against `scrooges_ledger` and it found nothing. That doesn't prove it can't be automated, but a player will have to actually understand the VM instead of just throwing a solver at it.

**Not tested on a range Kali yet:** once the range is up, I'll check on a player workstation that challenge 1 runs in DOSBox, challenge 2 in YABCHIP8 and challenge 5 in `qemu-riscv64`.
