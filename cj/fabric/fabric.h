#ifndef CJ_FABRIC_H
#define CJ_FABRIC_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

enum {
    MAX_IMAGE = 4 * 1024 * 1024, MAX_CODE = 262144,
    MAX_FUNCTIONS = 4096, MAX_PARAMS = 255, MAX_SLOTS = 4096,
    MAX_CONTROL = 128, MAX_FRAMES = 1024, MAX_STACK = 65536
};

typedef enum { TY_INT = 1, TY_BOOL, TY_TEXT, TY_LIST } Type;
typedef enum {
    OP_STOP, OP_INT, OP_FALSE, OP_TRUE, OP_TEXT, OP_LOAD, OP_STORE,
    OP_DROP, OP_CALL, OP_HOST, OP_RET, OP_NEG, OP_NOT, OP_ADD, OP_SUB,
    OP_MUL, OP_DIV, OP_MOD, OP_EQ, OP_NE, OP_LT, OP_LE, OP_GT, OP_GE,
    OP_IF, OP_ELSE, OP_END, OP_LOOP, OP_TEST, OP_REPEAT, OP_AND,
    OP_OR, OP_JOIN
} Op;

typedef struct {
    Op op;
    uint32_t arg;        /* index, byte length, builtin ID or resolved target */
    int64_t number;      /* INT */
    const char *bytes;   /* TEXT points into the image */
    Type type;           /* verifier sets operand type for EQ and NE */
} Insn;

typedef struct {
    Type result;
    uint32_t argc;
    Type params[MAX_PARAMS];
    Insn *code;
    uint32_t count;
} Function;

typedef struct {
    uint32_t count, entry;
    Function *functions;
} Program;

enum { HOST_COUNT = 17 };
extern const char *const host_sigs[HOST_COUNT]; /* result first, ITBL */
void fabric_init(void);
uint64_t instruction_budget(void);
_Noreturn void fabric_error(const char *message);
void *fabric_alloc(size_t bytes);  /* zeroed, freed on process exit */
Program load_program(const char *path);
/* Keep data alive and unchanged until the last use of the program. */
Program load_image(const unsigned char *data, size_t length);
void verify_program(Program p);
int64_t execute(Program p, uint64_t fuel, int stats, int argc, char **argv);
/* Sequential runs of verified programs may share fuel. Streams remain
   caller-owned. A trap terminates the process, as in the standalone VM. */
int64_t execute_io(Program p, uint64_t *fuel, int stats, int argc, char **argv,
                   FILE *input, FILE *output);

#endif
