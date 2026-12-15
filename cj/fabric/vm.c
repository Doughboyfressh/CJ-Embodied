/* FAB1 reference execution. Only run programs accepted by verify_program.
   Verification supplies type, stack shape and jump target information.
   Execution supplies checked primitives, per-run memory and output limits,
   and an instruction budget that can span successive programs. */
#include "fabric.h"

#define ARENA_LIMIT (128u * 1024 * 1024)
#define OUTPUT_LIMIT (16u * 1024 * 1024)

static size_t arena_left;
static void reserve_block(size_t bytes) {
    if (bytes > arena_left) fabric_error("arena limit exceeded");
    arena_left -= bytes;
}

#define ORIGIN_EMBEDDED
#define ORIGIN_RESERVE reserve_block
#include "origin.h"

/* Bool values use the integer member and are always 0 or 1. */
typedef union {
    int64_t i;
    OText text;
    OList list;
} Slot;

typedef struct {
    const Insn *code;
    uint32_t pc;
    size_t base;
} Frame;

static bool equal(Type type, Slot a, Slot b) {
    switch (type) {
        case TY_INT: case TY_BOOL: return a.i == b.i;
        case TY_TEXT: return o_eqtext(a.text, b.text);
        case TY_LIST: return a.list == b.list;
    }
    fabric_error("missing equality operand type");
}

/* The verifier checks arity and argument types against host_sigs. Charge
   all bytes before an output call so a rejected write emits no prefix. */
static Slot invoke(uint32_t id, const Slot *a, size_t *output_left) {
    if (id <= 2) {
        uint64_t n = (uint64_t)a[0].text.len + (id == 1 ? 0u : 1u);
        if (n > *output_left) fabric_error("output limit exceeded");
        *output_left -= (size_t)n;
    }
    switch (id) {
        case  0: return (Slot){.i = o_print(a[0].text)};
        case  1: return (Slot){.i = o_write(a[0].text)};
        case  2: o_fail(a[0].text);
        case  3: return (Slot){.text = o_read()};
        case  4: return (Slot){.text = o_arg(a[0].i)};
        case  5: return (Slot){.i = o_argc()};
        case  6: return (Slot){.i = o_len(a[0].text)};
        case  7: return (Slot){.i = o_at(a[0].text, a[1].i)};
        case  8: return (Slot){.text = o_slice(a[0].text, a[1].i, a[2].i)};
        case  9: return (Slot){.text = o_cat(a[0].text, a[1].text)};
        case 10: return (Slot){.text = o_str(a[0].i)};
        case 11: return (Slot){.text = o_chr(a[0].i)};
        case 12: return (Slot){.list = o_list()};
        case 13: return (Slot){.i = o_push(a[0].list, a[1].i)};
        case 14: return (Slot){.i = o_get(a[0].list, a[1].i)};
        case 15: return (Slot){.i = o_set(a[0].list, a[1].i, a[2].i)};
        case 16: return (Slot){.i = o_size(a[0].list)};
        default: fabric_error("unknown host function");
    }
}

int64_t execute(Program p, uint64_t fuel, int stats, int argc, char **argv) {
    return execute_io(p, &fuel, stats, argc, argv, stdin, stdout);
}

/* All calls in one execution share a stack. Caller arguments already occupy
   the first slots of a new frame. RET replaces the frame with one result. */
int64_t execute_io(Program p, uint64_t *fuel, int stats, int argc, char **argv,
                   FILE *input, FILE *output) {
    static bool registered;
    if (!registered) {
        if (atexit(rt_release) != 0) rt_trap("cannot register cleanup");
        registered = true;
    }
    if (!input || !output || !fuel) fabric_error("missing execution context");
    rt_input = input;
    rt_output = output;
    rt_argc = argc;
    rt_argv = argv;
    arena_left = ARENA_LIMIT;
    size_t output_left = OUTPUT_LIMIT;
    Slot *stack = fabric_alloc(MAX_STACK * sizeof *stack);
    Frame *frames = fabric_alloc(MAX_FRAMES * sizeof *frames);
    size_t top = 0, depth = 1, peak_slots = 0, peak_frames = 1;
    frames[0] = (Frame){p.functions[p.entry].code, 0, 0};
    uint64_t steps = 0;

    for (;;) {
        if (steps == *fuel) fabric_error("fuel exhausted");
        ++steps;
        Frame *f = &frames[depth - 1];
        const Insn *ins = &f->code[f->pc++];
        uint32_t arg = ins->arg;
        /* Only these instructions grow the stack directly. Calls grow it
           through the callee. A nullary HOST also needs one free slot. */
        if (top == MAX_STACK && ins->op >= OP_INT && ins->op <= OP_LOAD)
            fabric_error("stack limit exceeded");
        switch (ins->op) {
            case OP_INT:   stack[top++].i = ins->number; break;
            case OP_TRUE:  stack[top++].i = 1; break;
            case OP_FALSE: stack[top++].i = 0; break;
            case OP_TEXT:  stack[top++].text = (OText){ins->bytes, arg}; break;
            case OP_LOAD:  stack[top++] = stack[f->base + arg]; break;
            case OP_STORE: stack[f->base + arg] = stack[--top]; break;
            case OP_DROP:  --top; break;
            case OP_CALL: {
                if (depth == MAX_FRAMES) fabric_error("frame limit exceeded");
                const Function *callee = &p.functions[arg];
                frames[depth++] = (Frame){callee->code, 0, top - callee->argc};
                if (depth > peak_frames) peak_frames = depth;
                break;
            }
            case OP_HOST:
                top -= strlen(host_sigs[arg]) - 1;
                if (top == MAX_STACK) fabric_error("stack limit exceeded");
                stack[top] = invoke(arg, stack + top, &output_left);
                ++top;
                break;
            case OP_RET:
                stack[f->base] = stack[top - 1];
                top = f->base + 1;
                if (--depth == 0) {
                    int64_t status = stack[0].i;
                    if (fflush(output) == EOF) rt_trap("stdout write failed");
                    if (status < 0 || status > 255) rt_trap("exit status out of range");
                    if (stats) {
                        fprintf(stderr, "fabric: steps=%" PRIu64 " peak_slots=%zu peak_frames=%zu\n",
                                steps, peak_slots, peak_frames);
                    }
                    *fuel -= steps;
                    rt_release();
                    rt_input = rt_output = NULL;
                    rt_argc = 0;
                    rt_argv = NULL;
                    return status;
                }
                break;
            case OP_NEG: stack[top - 1].i = o_neg(stack[top - 1].i); break;
            case OP_NOT: stack[top - 1].i = !stack[top - 1].i; break;
            case OP_EQ: case OP_NE: {
                bool same = equal(ins->type, stack[top - 2], stack[top - 1]);
                --top;
                stack[top - 1].i = ins->op == OP_EQ ? same : !same;
                break;
            }
            case OP_ADD: case OP_SUB: case OP_MUL: case OP_DIV: case OP_MOD:
            case OP_LT: case OP_LE: case OP_GT: case OP_GE: {
                int64_t a = stack[top - 2].i, b = stack[top - 1].i;
                --top;
                int64_t *dst = &stack[top - 1].i;
                switch (ins->op) {
                    case OP_ADD: *dst = o_add(a, b); break;
                    case OP_SUB: *dst = o_sub(a, b); break;
                    case OP_MUL: *dst = o_mul(a, b); break;
                    case OP_DIV: *dst = o_div(a, b); break;
                    case OP_MOD: *dst = o_mod(a, b); break;
                    case OP_LT: *dst = a < b; break;
                    case OP_LE: *dst = a <= b; break;
                    case OP_GT: *dst = a > b; break;
                    case OP_GE: *dst = a >= b; break;
                    default: fabric_error("invalid integer operator");
                }
                break;
            }
            case OP_IF: case OP_TEST:
                if (!stack[--top].i) f->pc = arg;
                break;
            case OP_ELSE: case OP_REPEAT:
                f->pc = arg;
                break;
            case OP_AND: case OP_OR:
                if (stack[top - 1].i == (ins->op == OP_OR)) f->pc = arg;
                else --top;
                break;
            case OP_END: case OP_JOIN: case OP_LOOP:
                break;
            case OP_STOP: fabric_error("unexpected function terminator");
        }
        if (top > peak_slots) peak_slots = top;
    }
}
