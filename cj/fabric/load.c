#include "fabric.h"

#include <stdio.h>
#include <string.h>

/* Wire order. Each signature gives the return type before its arguments. */
const char *const host_sigs[HOST_COUNT] = {
    "IT", "IT", "IT", "T", "TI", "I",       /* print write fail read arg argc */
    "IT", "ITI", "TTII", "TTT", "TI", "TI", /* len at slice cat str chr */
    "L", "ILI", "ILI", "ILII", "IL"         /* list push get set size */
};

typedef struct {
    const unsigned char *next;
    size_t left;
} Reader;

Program load_program(const char *path) {
    FILE *file = fopen(path, "rb");
    if (!file) fabric_error("cannot open image");
    /* One extra byte distinguishes a full image from a truncated oversized one. */
    unsigned char *data = fabric_alloc(MAX_IMAGE + 1);
    size_t length = fread(data, 1, MAX_IMAGE + 1, file);
    int failed = ferror(file);
    if (fclose(file) != 0 || failed) fabric_error("cannot read image");
    return load_image(data, length);
}

static const unsigned char *take(Reader *r, size_t n) {
    if (n > r->left) fabric_error("truncated image");
    const unsigned char *start = r->next;
    r->next += n;
    r->left -= n;
    return start;
}

static uint32_t word(Reader *r) {
    const unsigned char *b = take(r, 4);
    return (uint32_t)b[0] | (uint32_t)b[1] << 8 |
           (uint32_t)b[2] << 16 | (uint32_t)b[3] << 24;
}

static Type value_type(Reader *r) {
    unsigned char tag = *take(r, 1);
    if (tag < TY_INT || tag > TY_LIST) fabric_error("invalid type tag");
    return (Type)tag;
}

static void operand(Reader *r, Insn *in) {
    switch (in->op) {
    case OP_INT: {
        uint32_t lo = word(r);
        uint32_t hi = word(r);
        if (hi > INT32_MAX) fabric_error("integer literal outside Int range");
        in->number = (int64_t)hi << 32 | lo;
        break;
    }
    case OP_TEXT:
        in->arg = word(r);
        in->bytes = (const char *)take(r, in->arg);
        break;
    case OP_LOAD:
    case OP_STORE:
    case OP_CALL:
        in->arg = word(r);
        break;
    case OP_HOST:
        in->arg = *take(r, 1);
        break;
    default:
        break;
    }
}

Program load_image(const unsigned char *data, size_t length) {
    if (length > MAX_IMAGE) fabric_error("image too large");
    if (!data) fabric_error("missing image");
    Reader r = {data, length};
    if (memcmp(take(&r, 4), "FAB1", 4) != 0) fabric_error("expected FAB1 header");
    Program p = {0};
    p.count = word(&r);
    p.entry = word(&r);
    if (!p.count || p.count > MAX_FUNCTIONS) fabric_error("invalid function count");
    p.functions = fabric_alloc(p.count * sizeof(Function));

    /* All functions share a single pool. Every instruction occupies at least
       one image byte. Operands and function terminators can only reduce usage. */
    size_t capacity = r.left < MAX_CODE ? r.left : MAX_CODE;
    Insn *code = fabric_alloc(capacity * sizeof(Insn));
    size_t used = 0;
    for (uint32_t i = 0; i < p.count; ++i) {
        Function *f = &p.functions[i];
        f->result = value_type(&r);
        f->argc = word(&r);
        if (f->argc > MAX_PARAMS) fabric_error("too many parameters");
        for (uint32_t j = 0; j < f->argc; ++j) f->params[j] = value_type(&r);

        f->code = code + used;
        for (;;) {
            unsigned char op = *take(&r, 1);
            if (op == OP_STOP) break;
            if (op > OP_JOIN) fabric_error("unknown opcode");
            if (used == capacity) fabric_error("too many instructions");
            code[used].op = (Op)op;
            operand(&r, &code[used]);
            ++used;
            ++f->count;
        }
    }
    if (r.left) fabric_error("trailing data after last function");
    return p;
}
