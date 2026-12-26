"""A map (item list) of a catalog that another mod's tool wrote: its block can hold unused room after the last pair. The game's own files
have none, and our writers count on that. own_block() cuts the room off, but only when nothing in the file points into it."""
import struct, sys

WHOSE = ("the game's clothing catalog (in pack\\story000) was changed by another mod in a way this installer cannot build on. "
         "Take that mod out or put the original file back, then run Install.bat again")


def own_block(p, bi, off, used):
    have = len(p.bdata[bi])
    if off or used > have or used == 0: sys.exit(f'{WHOSE} [{off:#x}, {used} of {have}]')
    for b in p.bdata:   # a reference: block number from 1 in bits 0-19, place in the block in bits 20-55; they stand at multiples of 8
        for r in memoryview(bytes(b[:len(b) & ~7])).cast('Q'):
            if r & 0xFFFFF == bi + 1 and used <= (r >> 20 & 0xFFFFFFFFF) < have: sys.exit(f'{WHOSE} [in use, {used} of {have}]')
    del p.bdata[bi][used:]
