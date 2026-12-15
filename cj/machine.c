/* CJ's executable. The compiler, learner and world have distinct verified
   images. A step shares one Fabric budget and publishes only a complete reply. */
#define _POSIX_C_SOURCE 200809L
#include "fabric.h"
#include <stdlib.h>
#include <string.h>

typedef struct {
    const unsigned char *data;
    size_t size;
} Bytes;

typedef int (*Native)(int, char **, FILE *, FILE *);
typedef struct {
    Bytes source, image;
    Native native;
} Component;

int native_kernel(int, char **, FILE *, FILE *);
int native_terra(int, char **, FILE *, FILE *);
#include "components.h"  /* source and images from this build */

static uint64_t fuel;
static int stats, native_mode;

static void publish(Bytes b) {
    if (fwrite(b.data, 1, b.size, stdout) != b.size || fflush(stdout))
        fabric_error("cannot publish reply");
}

static FILE *reader(Bytes b) {
    FILE *f = fmemopen((void *)b.data, b.size, "r");
    if (!f) fabric_error("cannot open input");
    return f;
}

/* Buffer every stage locally. Even a trap after partial output cannot
   publish an action or expose another stage's input to the guest. */
static Bytes capture(Component program, int argc, char **argv, FILE *input, int *exit_code) {
    char *data = NULL;
    size_t count = 0;
    FILE *output = open_memstream(&data, &count);
    if (!output) fabric_error("cannot open output");
    int64_t status;
    if (native_mode) {
        if (!program.native) fabric_error("no native translation");
        status = program.native(argc, argv, input, output);
    } else {
        Program p = load_image(program.image.data, program.image.size);
        verify_program(p);
        status = execute_io(p, &fuel, stats, argc, argv, input, output);
    }
    if (fclose(output)) fabric_error("cannot finish output");
    if (input != stdin && fclose(input)) fabric_error("cannot finish input");
    if (exit_code) *exit_code = (int)status;
    else if (status != 0) exit((int)status);
    return (Bytes){(unsigned char *)data, count};
}

/* Internal stages must succeed before the next stage sees their output. */
static Bytes call(Component program, int argc, char **argv, FILE *input) {
    return capture(program, argc, argv, input, NULL);
}

static Bytes compile(FILE *source) {
    char *args[] = {"--fabric"};
    return call(origin, 1, args, source);
}

static void verify_build(void) {
    const Component *parts[] = {&origin, &kernel, &terra};
    for (size_t i = 0; i < sizeof parts / sizeof *parts; ++i) {
        const Component *part = parts[i];
        Bytes rebuilt = compile(reader(part->source));
        if (rebuilt.size != part->image.size ||
            memcmp(rebuilt.data, part->image.data, rebuilt.size))
            fabric_error("embedded Origin build mismatch");
        verify_program(load_image(part->image.data, part->image.size));
        free((void *)rebuilt.data);
    }
    puts("{\"origin\":true,\"kernel\":true,\"terra\":true}");
}

/* On input only the first two bytes are private (scene and bias).
   The kernel sees query and history. Terra receives a frozen command
   without the history. Only the public event returns to the kernel. */
static void step(void) {
    unsigned char *packet = fabric_alloc(MAX_IMAGE + 1);
    size_t n = fread(packet, 1, MAX_IMAGE + 1, stdin);
    if (ferror(stdin) || n < 6 || n > MAX_IMAGE || (n - 6) % 5 ||
        packet[0] > 4 || packet[1] > 5 || !packet[2])
        fabric_error("invalid CJ step");
    char *act[] = {"act"};
    Bytes plan = call(kernel, 1, act, reader((Bytes){packet + 2, n - 2}));
    if (plan.size < 3 || plan.data[plan.size - 3] != '\n')
        fabric_error("missing motor command");
    plan.size -= 2;
    unsigned char tick = plan.data[plan.size], drive = plan.data[plan.size + 1];
    unsigned char action[] = {packet[0], packet[1], packet[2], packet[3], tick, drive};
    Bytes signal = call(terra, 0, NULL, reader((Bytes){action, sizeof action}));
    if (signal.size != 1 || signal.data[0] > 1) fabric_error("invalid world signal");

    /* Ask Continuum to accept the new public event before exposing it. */
    unsigned char *history = fabric_alloc(n + 3);
    memcpy(history + 4, packet + 6, n - 6);
    unsigned char event[] = {packet[2], packet[3], packet[4], tick, signal.data[0]};
    memcpy(history + n - 2, event, sizeof event);
    Bytes accepted = call(kernel, 0, NULL, reader((Bytes){history, n + 3}));
    publish(plan);
    publish(accepted);
    publish((Bytes){event, sizeof event});
    free((void *)plan.data);
    free((void *)signal.data);
    free((void *)accepted.data);
}

int main(int argc, char **argv) {
    int exit_code = 0;
    fabric_init();
    if (argc > 1 && strcmp(argv[1], "--native") == 0) {
        native_mode = 1;
        --argc;
        ++argv;
    }
    if (!native_mode) fuel = instruction_budget();
    const char *s = getenv("FABRIC_STATS");
    stats = s && strcmp(s, "1") == 0;
    const char *cmd = argc > 1 ? argv[1] : "";
    if (!native_mode && (strcmp(cmd, "run") == 0 ||
                         (argc == 2 && strcmp(cmd, "compile") == 0))) {
        Bytes image = compile(stdin);
        if (strcmp(cmd, "run") == 0) {
            Component guest = {.image = image};
            /* The compiler consumed stdin. The program receives an empty stream. */
            Bytes result = capture(guest, argc - 2, argv + 2, stdin, &exit_code);
            publish(result);
            free((void *)result.data);
        } else {
            publish(image);
        }
        free((void *)image.data);
    } else if (argc == 2 && !native_mode && strcmp(cmd, "verify") == 0) {
        verify_build();
    } else if (argc == 2 && strcmp(cmd, "step") == 0) {
        step();
    } else if (argc == 2 && (!strcmp(cmd, "kernel") || !strcmp(cmd, "terra"))) {
        Bytes result = call(!strcmp(cmd, "kernel") ? kernel : terra, 0, NULL, stdin);
        publish(result);
        free((void *)result.data);
    } else {
        fabric_error("expected verify, compile, run [ARGS], [--native] kernel, terra or step");
    }
    return exit_code;
}
