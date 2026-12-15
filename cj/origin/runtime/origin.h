/* Origin 0.1 runtime. Generated programs are single C11 translation units. */
#ifndef CJ_ORIGIN_H
#define CJ_ORIGIN_H

#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(CHAR_BIT == 8, "Origin requires 8-bit bytes");

typedef struct { const char *data; int64_t len; } OText;
typedef struct rt_List { int64_t *data; int64_t len, capacity; } *OList;

static _Noreturn void rt_trap(const char *message) {
    fprintf(stderr, "origin: %s\n", message);
    exit(1);
}

/* Check before doing signed arithmetic. C's overflowing operations are undefined. */
static inline int64_t o_add(int64_t a, int64_t b) {
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b))
        rt_trap("integer overflow");
    return a + b;
}
static inline int64_t o_sub(int64_t a, int64_t b) {
    if ((b > 0 && a < INT64_MIN + b) || (b < 0 && a > INT64_MAX + b))
        rt_trap("integer overflow");
    return a - b;
}
static inline int64_t o_neg(int64_t a) { return o_sub(0, a); }
static inline int64_t o_mul(int64_t a, int64_t b) {
    if ((a > 0 && (b > INT64_MAX / a || b < INT64_MIN / a)) ||
        (a < 0 && (b > 0 ? a < INT64_MIN / b : b < INT64_MAX / a)))
        rt_trap("integer overflow");
    return a * b;
}
static inline void rt_check_division(int64_t a, int64_t b) {
    if (b == 0) rt_trap("division by zero");
    if (a == INT64_MIN && b == -1) rt_trap("integer overflow");
}
static inline int64_t o_div(int64_t a, int64_t b) {
    rt_check_division(a, b);
    return a / b;
}
static inline int64_t o_mod(int64_t a, int64_t b) {
    rt_check_division(a, b);
    return a % b;
}

/* One arena per execution. Slices and aliases stay valid for the entire run.
   Each header and each allocation is aligned for any ordinary C object. */
typedef struct rt_Block {
    struct rt_Block *next;
    size_t free;
    max_align_t alignment;
} rt_Block;
static rt_Block *rt_arena;

static void rt_release(void) {
    while (rt_arena) {
        rt_Block *old = rt_arena;
        rt_arena = old->next;
        free(old);
    }
}
static inline void *rt_alloc(int64_t count, size_t width) {
    const size_t align = _Alignof(max_align_t);
    if (count < 0 || (uintmax_t)count > (SIZE_MAX - sizeof(rt_Block) - align) / width)
        rt_trap("allocation too large");
    size_t n = (size_t)count * width;
    n = n ? (n + align - 1) / align * align : align;
    if (!rt_arena || n > rt_arena->free) {
        const size_t room = n > 16384 ? n : 16384;
#ifdef ORIGIN_RESERVE
        ORIGIN_RESERVE(sizeof(rt_Block) + room);
#endif
        rt_Block *b = malloc(sizeof *b + room);
        if (!b) rt_trap("out of memory");
        b->next = rt_arena;
        b->free = room;
        rt_arena = b;
    }
    rt_arena->free -= n;
    return (char *)(rt_arena + 1) + rt_arena->free;
}

/* Immutable byte strings. Runtime operations never assume a trailing NUL. */
static inline OText o_text(const char *s) {
    size_t len = strlen(s);
    if (len > INT64_MAX) rt_trap("text too long");
    return (OText){s, (int64_t)len};
}
static inline int64_t o_len(OText s) { return s.len; }
static inline bool o_eqtext(OText a, OText b) {
    return a.len == b.len && memcmp(a.data, b.data, (size_t)a.len) == 0;
}
static inline int64_t o_at(OText s, int64_t i) {
    if (i < 0 || i >= s.len) rt_trap("text index out of bounds");
    return ((const unsigned char *)s.data)[i];
}
static inline OText o_slice(OText s, int64_t start, int64_t end) {
    if (start < 0 || end < start || end > s.len) rt_trap("slice out of bounds");
    return (OText){s.data + start, end - start};
}
static inline OText o_cat(OText a, OText b) {
    if (!a.len) return b;
    if (!b.len) return a;
    int64_t length = o_add(a.len, b.len);
    char *data = rt_alloc(length, 1);
    memcpy(data, a.data, (size_t)a.len);
    memcpy(data + a.len, b.data, (size_t)b.len);
    return (OText){data, length};
}
static inline OText o_chr(int64_t code) {
    if (code < 0 || code > 255) rt_trap("byte out of range");
    unsigned char *data = rt_alloc(1, 1);
    *data = (unsigned char)code;
    return (OText){(char *)data, 1};
}
static inline OText o_str(int64_t n) {
    char *data = rt_alloc(21, 1);
    int length = snprintf(data, 21, "%" PRId64, n);
    if (length < 0 || length >= 21) rt_trap("integer formatting failed");
    return (OText){data, length};
}

/* Lists have identity. Growth moves the data but never the list handle. */
static inline OList o_list(void) {
    OList xs = rt_alloc(1, sizeof *xs);
    *xs = (struct rt_List){NULL, 0, 0};
    return xs;
}
static inline int64_t o_size(OList xs) { return xs->len; }
static inline int64_t o_push(OList xs, int64_t value) {
    if (xs->len == xs->capacity) {
        int64_t cap = xs->capacity ? o_mul(xs->capacity, 2) : 8;
        int64_t *data = rt_alloc(cap, sizeof *data);
        if (xs->len) memcpy(data, xs->data, (size_t)xs->len * sizeof *data);
        xs->data = data;
        xs->capacity = cap;
    }
    xs->data[xs->len++] = value;
    return value;
}
static inline int64_t *rt_element(OList xs, int64_t i) {
    if (i < 0 || i >= xs->len) rt_trap("list index out of bounds");
    return xs->data + i;
}
static inline int64_t o_get(OList xs, int64_t i) { return *rt_element(xs, i); }
static inline int64_t o_set(OList xs, int64_t i, int64_t value) {
    *rt_element(xs, i) = value;
    return value;
}

/* Embedders can supply private streams per execution. */
static FILE *rt_input, *rt_output;
static inline OText o_read(void) {
    FILE *input = rt_input ? rt_input : stdin;
    if (feof(input)) return o_text("");
    int64_t n = 0, capacity = 4096;
    char *data = rt_alloc(capacity, 1);
    for (;;) {
        size_t taken = fread(data + n, 1, (size_t)(capacity - n), input);
        n += (int64_t)taken;
        if (ferror(input)) rt_trap("stdin read failed");
        if (feof(input)) return (OText){data, n};
        if (n == capacity) {
            capacity = o_mul(capacity, 2);
            char *next = rt_alloc(capacity, 1);
            memcpy(next, data, (size_t)n);
            data = next;
        }
    }
}
static inline int64_t o_write(OText s) {
    FILE *output = rt_output ? rt_output : stdout;
    if (fwrite(s.data, 1, (size_t)s.len, output) != (size_t)s.len)
        rt_trap("stdout write failed");
    return 0;
}
static inline int64_t o_print(OText s) {
    o_write(s);
    if (fputc('\n', rt_output ? rt_output : stdout) == EOF) rt_trap("stdout write failed");
    return 0;
}
static inline _Noreturn int64_t o_fail(OText s) {
    fwrite(s.data, 1, (size_t)s.len, stderr);
    fputc('\n', stderr);
    exit(1);
}

static int rt_argc;
static char **rt_argv;
static inline int64_t o_argc(void) { return rt_argc; }
static inline OText o_arg(int64_t n) {
    return o_text(n < 0 || n >= rt_argc ? "" : rt_argv[n]);
}

#ifndef ORIGIN_EMBEDDED
static int64_t o_main(void);

int main(int argc, char **argv) {
    rt_argc = argc ? argc - 1 : 0;
    rt_argv = argc ? argv + 1 : argv;
    if (atexit(rt_release) != 0) rt_trap("cannot register cleanup");
    int64_t status = o_main();
    if (fflush(stdout) == EOF) rt_trap("stdout write failed");
    if (status < 0 || status > 255) rt_trap("exit status out of range");
    return (int)status;
}
#endif
#endif
