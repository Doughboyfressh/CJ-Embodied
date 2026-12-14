/* FAB1 has structured control flow. A branch can read or update the slots
   it inherits, but cannot pop them or change their types. Consequently one
   linear pass can prove stack agreement at every join and loop back edge. */
#include "fabric.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    Op phase;
    uint32_t floor;
    uint32_t start;      /* loop head */
    uint32_t branch;     /* instruction waiting for a forward target */
} Scope;

typedef struct {
    uint32_t fn, pc;
    Type slots[MAX_SLOTS];
    uint32_t height;
    Scope scopes[MAX_CONTROL + 1];   /* slot zero protects parameters */
    uint32_t depth;
} Check;

static _Noreturn void reject(const Check *c, const char *message) {
    char buffer[160];
    snprintf(buffer, sizeof buffer, "function %" PRIu32 " instruction %" PRIu32 ": %s",
             c->fn, c->pc, message);
    fabric_error(buffer);
}

static void push(Check *c, Type type) {
    if (c->height == MAX_SLOTS) reject(c, "function slot limit exceeded");
    c->slots[c->height++] = type;
}

static Type pop(Check *c) {
    if (c->height <= c->scopes[c->depth].floor) reject(c, "stack underflow");
    return c->slots[--c->height];
}

static void take(Check *c, Type expected) {
    if (pop(c) != expected) reject(c, "operand type mismatch");
}

static Type slot(const Check *c, uint32_t index) {
    if (index >= c->height) reject(c, "invalid slot index");
    return c->slots[index];
}

static Type host_type(char code) {
    switch (code) {
    case 'I': return TY_INT;
    case 'B': return TY_BOOL;
    case 'T': return TY_TEXT;
    case 'L': return TY_LIST;
    default: fabric_error("invalid host signature");
    }
}

static void open_scope(Check *c, Op phase) {
    if (c->depth == MAX_CONTROL) reject(c, "control nesting limit exceeded");
    c->scopes[++c->depth] = (Scope){phase, c->height, c->pc, c->pc};
}

static void balanced(const Check *c) {
    if (c->height != c->scopes[c->depth].floor) reject(c, "unbalanced control stack");
}

static void verify_function(Program p, uint32_t index) {
    const Function *fn = &p.functions[index];
    Insn *code = fn->code;
    Check c;
    c.fn = index;
    c.pc = fn->count ? fn->count - 1 : 0;
    if (!fn->count || code[c.pc].op != OP_RET)
        reject(&c, "function must end with RET");

    c.depth = 0;
    c.height = fn->argc;
    c.scopes[0] = (Scope){OP_STOP, fn->argc, 0, 0};
    for (uint32_t i = 0; i < fn->argc; ++i) c.slots[i] = fn->params[i];

    for (c.pc = 0; c.pc < fn->count; ++c.pc) {
        Insn *ins = &code[c.pc];
        Scope *scope = &c.scopes[c.depth];
        switch (ins->op) {
        case OP_INT: push(&c, TY_INT); break;
        case OP_TRUE: case OP_FALSE: push(&c, TY_BOOL); break;
        case OP_TEXT: push(&c, TY_TEXT); break;
        case OP_LOAD: push(&c, slot(&c, ins->arg)); break;
        case OP_STORE: {
            Type value = pop(&c);
            if (slot(&c, ins->arg) != value) reject(&c, "invalid store type");
            break;
        }
        case OP_DROP: pop(&c); break;
        case OP_CALL: {
            if (ins->arg >= p.count) reject(&c, "invalid function index");
            const Function *callee = &p.functions[ins->arg];
            for (uint32_t n = callee->argc; n; --n) take(&c, callee->params[n - 1]);
            push(&c, callee->result);
            break;
        }
        case OP_HOST: {
            if (ins->arg >= HOST_COUNT) reject(&c, "invalid builtin index");
            const char *sig = host_sigs[ins->arg];
            for (size_t n = strlen(sig); n > 1; --n) take(&c, host_type(sig[n - 1]));
            push(&c, host_type(sig[0]));
            break;
        }
        case OP_RET:
            /* Check even dead instructions, using the stack with the return
               value removed. A nested return still needs a matching close. */
            take(&c, fn->result);
            break;
        case OP_NEG: take(&c, TY_INT); push(&c, TY_INT); break;
        case OP_NOT: take(&c, TY_BOOL); push(&c, TY_BOOL); break;
        case OP_ADD: case OP_SUB: case OP_MUL: case OP_DIV: case OP_MOD:
            take(&c, TY_INT);
            take(&c, TY_INT);
            push(&c, TY_INT);
            break;
        case OP_LT: case OP_LE: case OP_GT: case OP_GE:
            take(&c, TY_INT);
            take(&c, TY_INT);
            push(&c, TY_BOOL);
            break;
        case OP_EQ: case OP_NE:
            ins->type = pop(&c);
            take(&c, ins->type);
            push(&c, TY_BOOL);
            break;
        case OP_IF: case OP_AND: case OP_OR:
            take(&c, TY_BOOL);
            open_scope(&c, ins->op);
            break;
        case OP_ELSE:
            if (scope->phase != OP_IF) reject(&c, "unexpected ELSE");
            balanced(&c);
            code[scope->branch].arg = c.pc + 1;
            scope->phase = OP_ELSE;
            scope->branch = c.pc;
            break;
        case OP_END:
            if (scope->phase != OP_IF && scope->phase != OP_ELSE)
                reject(&c, "unexpected END");
            balanced(&c);
            code[scope->branch].arg = c.pc + 1;
            --c.depth;
            break;
        case OP_LOOP:
            open_scope(&c, OP_LOOP);
            break;
        case OP_TEST:
            if (scope->phase != OP_LOOP) reject(&c, "unexpected TEST");
            take(&c, TY_BOOL);
            balanced(&c);
            scope->phase = OP_TEST;
            scope->branch = c.pc;
            break;
        case OP_REPEAT:
            if (scope->phase != OP_TEST) reject(&c, "unexpected REPEAT");
            balanced(&c);
            code[scope->branch].arg = c.pc + 1;
            ins->arg = scope->start;
            --c.depth;
            break;
        case OP_JOIN:
            if (scope->phase != OP_AND && scope->phase != OP_OR)
                reject(&c, "unexpected JOIN");
            /* Both the short path and the evaluated RHS produce one Bool. */
            take(&c, TY_BOOL);
            balanced(&c);
            code[scope->branch].arg = c.pc + 1;
            --c.depth;
            push(&c, TY_BOOL);
            break;
        default: reject(&c, "invalid opcode");
        }
    }
    if (c.depth) reject(&c, "unclosed control structure");
}

void verify_program(Program p) {
    /* The decoder has already validated image sizes and signature encodings. */
    if (p.entry >= p.count) fabric_error("invalid entry index");
    const Function *entry = &p.functions[p.entry];
    if (entry->argc || entry->result != TY_INT) fabric_error("expected entry () -> Int");
    for (uint32_t i = 0; i < p.count; ++i) verify_function(p, i);
}
