#include "fabric.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Noreturn void fabric_error(const char *message) {
    fprintf(stderr, "fabric: %s\n", message);
    exit(1);
}

/* Image data and VM workspaces have one lifetime, including on traps. */
typedef struct Block {
    struct Block *next;
    max_align_t alignment;
} Block;
static Block *blocks;

static void release_blocks(void) {
    while (blocks) {
        Block *old = blocks;
        blocks = old->next;
        free(old);
    }
}

void *fabric_alloc(size_t bytes) {
    if (bytes > SIZE_MAX - sizeof(Block)) fabric_error("allocation too large");
    Block *block = calloc(1, sizeof(Block) + bytes);
    if (!block) fabric_error("out of memory");
    block->next = blocks;
    blocks = block;
    return block + 1;
}

void fabric_init(void) {
    if (atexit(release_blocks) != 0) fabric_error("cannot register cleanup");
}

uint64_t instruction_budget(void) {
    const char *s = getenv("FABRIC_FUEL");
    if (!s) return UINT64_C(100000000);
    if (!*s) fabric_error("empty FABRIC_FUEL");
    uint64_t n = 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9') fabric_error("invalid FABRIC_FUEL");
        uint64_t digit = (uint64_t)(*s - '0');
        if (n > (UINT64_MAX - digit) / 10) fabric_error("FABRIC_FUEL out of range");
        n = n * 10 + digit;
    }
    return n;
}

#ifndef FABRIC_EMBEDDED
int main(int argc, char **argv) {
    if (argc < 2) fabric_error("usage: fabric IMAGE [ARG...]");
    fabric_init();
    uint64_t fuel = instruction_budget();
    const char *stats = getenv("FABRIC_STATS");
    Program p = load_program(argv[1]);
    verify_program(p);
    return (int)execute(p, fuel, stats && strcmp(stats, "1") == 0, argc - 2, argv + 2);
}
#endif
