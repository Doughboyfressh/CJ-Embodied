# Origin 0.1 language reference

An Origin program is one source unit of named functions. Execution starts at
`fn main() -> Int`. Its result is the process exit status, from 0 through 255.

```origin
fn main() -> Int {
    let samples: List = list();
    push(samples, 7);
    push(samples, -2);
    print(cat("Total = ", str(total(samples))));
    return 0;
}

fn total(samples: List) -> Int {
    let i: Int = 0;
    let sum: Int = 0;
    while i < size(samples) {
        sum = sum + get(samples, i);
        i = i + 1;
    }
    return sum;
}
```

The program prints `Total = 5` followed by a newline. Function order is free.
Both forward calls and recursion are legal.

## Programs in this repository

Try the [greeting and sensor clock examples](../examples/README.md) to see
arguments and recursion. [CJ’s kernel](../cj/kernel) runs Soma, Continuum
and the learner. [Terra](../cj/terra/world.ori) computes the world’s response.
They run as separate images in [one CJ executable](../cj/machine.c), each
reading its own binary request with `read()`. The [compiler](../cj/origin/compiler)
runs there too. `./cj.sh verify` uses that compiler to reproduce all three
images on Fabric. `./cj.sh run examples/hello.ori Terra` compiles a file and
runs it with the argument `Terra` and an empty standard input stream.

The standalone development commands still support both compilation targets.
Check their types from the project root, then [run them on Fabric and
natively](fabric.md#run-terra-and-the-kernel).

```sh
./origin.sh check cj/terra/world.ori
./origin.sh check cj/kernel
```

The [kernel folder](../cj/kernel) contains four source files. The driver
and CJ use the [same assembly order](../cj/host/sources.py) and compile
them into one Origin program. Run the checks on the whole directory.
The former paths `cj/kernel.ori` and `cj/terra.ori` still work as driver
arguments.

## Source and tokens

- Source accepts printable ASCII (32–126), tab, LF and CR. Outside a literal,
  whitespace separates tokens and `//` starts a comment through the end of the line.
- Identifiers match `[A-Za-z_][A-Za-z_0-9]*`. Names are case sensitive.
  The reserved words are `fn let if else while return true false Int Bool Text List`.
- Decimal literals contain one or more digits. Leading zeroes are allowed.
  The largest literal is `9223372036854775807`. Minus is an operator, so spell
  the smallest signed value as `-9223372036854775807 - 1`.
- Text literals use double quotes. The only escapes are `\\`, `\"`, `\n`, `\r`
  and `\t`. Raw tabs and line breaks inside a literal are invalid.
- The compiler reports source locations as `line:col`, counting from 1.
  CR, LF and CRLF each count as one line break. A tab counts as one column.

## Grammar

Brackets mark an optional part, braces mark repetition and quotes mark
literal tokens. The next section gives operator binding.

```ebnf
program    = function { function } ;
function   = "fn" name "(" [ param { "," param } ] ")" "->" type block ;
param      = name ":" type ;
type       = "Int" | "Bool" | "Text" | "List" ;
block      = "{" { statement } "}" ;
statement  = "let" name ":" type "=" expr ";"
           | name "=" expr ";"
           | call ";"
           | "return" expr ";"
           | "if" expr block [ "else" block ]
           | "while" expr block ;
call       = name "(" [ expr { "," expr } ] ")" ;
expr       = unary { binary unary } ;
unary      = ("!" | "-") unary | primary ;
primary    = decimal | text | "true" | "false" | name | call | "(" expr ")" ;
binary     = "||" | "&&" | "==" | "!=" | "<" | "<=" | ">" | ">="
           | "+" | "-" | "*" | "/" | "%" ;
```

Each function has a unique name. Built-ins cannot be redefined. Calls must
match the exact parameter count and types. A call statement discards its
result. A return exits the current call immediately. The last statement in the
outer block of **every** function must be a return, even if both branches of
an earlier conditional return.

Parameters and initialized `let` bindings are mutable. A local becomes visible
after its initializer and lasts through the containing block. Local names
cannot repeat or hide any active parameter or local. Sibling blocks may use
the same name. Function and local names occupy separate namespaces.
There are no global variables.

## Types and evaluation

There are four types and no implicit conversions.

| Type | Meaning | Equality |
|---|---|---|
| `Int` | Signed 64-bit integer | Same value |
| `Bool` | `true` or `false` | Same value |
| `Text` | Immutable sequence of bytes, including zero bytes | Same bytes in order |
| `List` | Reference to a mutable sequence of `Int` values | Same list object |

Assignment and parameter passing copy the value. Copying a `List` reference
shares the list, so mutations through either reference are visible to both.

Operands and call arguments evaluate from left to right. Parentheses group
expressions. Prefix operators bind right to left. Binary operators of equal
precedence bind left to right.

| Strongest first | Operands | Result |
|---|---|---|
| Prefix `-`, `!` | `Int` for negation, `Bool` for logical inversion | Same type |
| `*`, `/`, `%` | Two `Int` values | `Int` |
| `+`, `-` | Two `Int` values | `Int` |
| `<`, `<=`, `>`, `>=` | Two `Int` values | `Bool` |
| `==`, `!=` | Any two of the same type | `Bool` |
| `&&` | Two `Bool` values | `Bool` |
| `\|\|` | Two `Bool` values | `Bool` |

Integer division truncates toward zero. The remainder has the dividend's sign
or is zero. For example, `-7 / 3` yields `-2` and `-7 % 3` yields `-1`.

Only `Bool` expressions can control branches and loops. An `if` runs just
the selected branch. A `while` retests its condition before each iteration.
Logical operators short-circuit. In the following function, a zero divisor
prevents the remainder operation from executing.

```origin
fn isMultiple(value: Int, divisor: Int) -> Bool {
    return divisor != 0 && value % divisor == 0;
}
```

## Built-in functions

All indices are zero-based. Text offsets count bytes.

| Signature | Behavior |
|---|---|
| `write(Text) -> Int` | Write bytes to standard output and return 0. |
| `print(Text) -> Int` | Write bytes followed by LF and return 0. |
| `read() -> Text` | Read remaining standard input through EOF. Further reads return empty text. |
| `fail(Text) -> Int` | Write the message and LF to standard error and exit with status 1. The call never returns. |
| `argc() -> Int` | Count user arguments, excluding the executable name. |
| `arg(Int) -> Text` | Read a user argument. Index 0 is the first. Missing or negative indices give empty text. |
| `len(Text) -> Int` | Count bytes. |
| `at(Text, Int) -> Int` | Read one byte as an integer from 0 through 255. |
| `slice(Text, Int, Int) -> Text` | Take bytes from the start index up to, excluding, the end index. Requires `0 <= start <= end <= len(text)`. |
| `cat(Text, Text) -> Text` | Concatenate two byte sequences. |
| `str(Int) -> Text` | Format a signed decimal integer. |
| `chr(Int) -> Text` | Construct a single byte from a value in 0 through 255. |
| `list() -> List` | Create a fresh empty list. |
| `size(List) -> Int` | Count elements. |
| `push(List, Int) -> Int` | Append a value and return it. |
| `get(List, Int) -> Int` | Read the element at the given index. |
| `set(List, Int, Int) -> Int` | Replace an existing element and return the new value. |

## Compiler limits

The self-hosted compiler limits the combined number of active block and
expression parser frames to 128. The function body and its return expression
each count. This guard applies during parsing. Runtime recursion uses the
native stack, so programs must also bound their recursion depth.

## Runtime traps

A trap reports a diagnostic on standard error and exits with status 1.
Each arithmetic operation checks for signed overflow, including unary negation.
Both division and remainder trap on a zero divisor and on the pair
`INT64_MIN` and `-1`. The remainder expression `INT64_MIN % -1` therefore
traps even though the mathematical remainder is zero. Here `INT64_MIN`
denotes the value −2⁶³.

Other traps include an invalid byte, text or list access outside its bounds,
an invalid slice, and a status outside 0–255. The C runtime also traps on
detected allocation and stream errors. Its temporary storage lasts until
process exit. Repeated concatenation of growing text can exhaust memory.
