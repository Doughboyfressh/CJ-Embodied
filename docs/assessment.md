# Can CJ learn when to trust a pattern?

Suppose seven tasks were solved by rules 4, 1, 4, 1, 4, 1, 4. Rule 4
won most often. But each time CJ saw 4, 1, 4 and then another solution,
the next solution was 1. Which observation should he request first?

CJ can test both ideas on the same saved lessons. He hides a solution,
builds a [search tree](search.md) using earlier lessons, then counts
how many questions the tree would have needed to identify the hidden
solution. This changes what CJ asks. He still needs a real report
before he can rule anything out.

## Try it in a new profile

Run the blocks in order from the repository root in one POSIX shell.
The first two lessons add 10 and 20. Then CJ learns four rules that
switch from the first calculation to the second at inputs 2, 3, 4 and 5.

```sh
memory="$(mktemp -d)/review.json"
./cj.sh "$memory" init >/dev/null
n=0
cj_record() {
    n=$((n + 1))
    last=$(./cj.sh "$memory" "$@" --op "demo-$n" |
        python3 -c 'import json, sys; print(json.load(sys.stdin)["event"]["id"])')
}
cj_save() {
    cj_record predict "$1" 0
    cj_record learn "$last"
}
cj_record teach a 0 10
cj_record teach a 1 11
cj_save a
cj_record teach b 0 20
cj_record teach b 1 21
cj_save b
for subject in p q r s; do
    cj_record catalog "$subject" v3
    cj_record scope "$subject" induce
done
cut=2
for subject in p q r s; do
    for x in $((cut-2)) $((cut-1)) "$cut" $((cut+1)); do
        if [ "$x" -lt "$cut" ]; then offset=10; else offset=20; fi
        cj_record teach "$subject" "$x" "$((x+offset))"
    done
    cj_save "$subject"
    cut=$((cut + 1))
done
```

Give eight subjects the same starting skills. Their measurements
reverse the calculations, adding 20 below the switch and 10 at or above it.
All four switches fit. Reserve one subject, `w`, for the new question.

```sh
for subject in w c d e f g h i; do
    cj_record catalog "$subject" v3
    cj_record scope "$subject" invent
    cj_record teach "$subject" 0 20
    cj_record teach "$subject" 6 16
done
cj_record predict w 3
prediction=$last
cj_review() {
    ./cj.sh "$memory" ask "How did you evaluate the search for $prediction?" --reply
}
cj_review
```

CJ starts with **w(3)**. Give him enough evidence to identify each of
the other seven switches. Leave the target untouched.

```sh
for subject in c d e f g h i; do
    case "$subject" in
        c|e|g|i) cj_record teach "$subject" 4 24 ;;
        d|f|h)   cj_record teach "$subject" 2 12 ;;
    esac
    support=$last
    cj_save "$subject"
done
cj_review
```

The first two solutions establish a history. Here are the inputs CJ
would have tried on the next five. Each policy uses only
solutions available before that trial to assign weights.

| Hidden alternative | Equal weights | All matches | Last two | Repeated pattern |
|---|---|---|---|---|
| 4 | 3, 4 | 3, 4 | 3, 4 | 3, 4 |
| 1 | 3, 2 | 4, 2 | 3, 2 | 3, 2 |
| 4 | 3, 4 | 2, 4 | 3, 4 | 3, 4 |
| 1 | 3, 2 | 4, 2 | 3, 2 | 2 |
| 4 | 3, 4 | 2, 4 | 3, 4 | 4 |
| **Total questions** | **10** | **10** | **10** | **8** |

The repeated pattern wins. CJ gives rule 1 two extra votes, one
for each earlier occurrence of 4, 1, 4 followed by 1. He starts with
**w(2)**. A report of 12 would isolate rule 1. A report of 22 would
leave three alternatives. Remove the last supporting report and check
again.

```sh
cj_record withdraw "$support"
cj_review
```

CJ now asks for **w(4)**. The last solution has lost its evidence,
and the remaining sequence ends in 1. The original prediction is
still disputed. No policy, score or imagined answer was written into
the profile.

## How the comparison works

CJ uses saved decisions from different subjects that still have valid
evidence. He skips duplicate saves, the target itself and any lesson
that depends on the target. A lesson qualifies as a test case only
if it matches one candidate and the current questions can distinguish
that candidate from every other one. CJ orders cases by the event that
saved each lesson.

All candidates start with weight one. A vote adds one to that weight.

| Policy, in tie order | Who gets extra votes? |
|---|---|
| `uniform` | Nobody. This tests whether experience helps at all. |
| `history` | Every matching candidate gets one per matching subject. Even an ambiguous match can vote here. |
| `recent` | Each of the last two qualifying solutions votes for its candidate. |
| `context` | Find the longest ending of the sequence that occurred at least twice before with a known next solution. Each such occurrence votes for the solution that followed it. Matches can overlap. Without a match, weights stay equal. |

With fewer than three qualifying solutions, CJ keeps the original
`history` behavior. Otherwise he sets the first two aside for training
and scores up to eight of the latest remaining cases. For each case
he uses only earlier votes, including any before the scoring window.
He constructs each tree before looking up the path to the hidden
answer. The lowest total question count wins. CJ recomputes weights
for that policy using all available lessons and builds the current tree.

These scores estimate what each policy would have done with **today's**
alternatives and questions. The journal may have changed since a lesson
was saved. In particular, a withdrawal can remove a case. During actual
use, CJ can also reconsider the search after each report. The trials
hold the tree fixed within a case. They measure neither past elapsed
time nor the chance of a correct answer.

## Does it help on new tasks?

Run these from the repository root after `./origin.sh build`.

```console
python3 tests/assessment_stream.py --full
python3 tests/assessment_trials.py --full
```

### Learning from CJ’s own solutions

In the [sequential test](../tests/assessment_stream.py), each method
starts with its own copy of the same four switches and an empty history
of solutions. The teacher supplies two identical starting reports per
task. The method chooses the next input before the teacher reveals
its output. CJ saves each solution through the ordinary journal. The
next task can use only what that run has already solved.

| Sixteen tasks per run | Adaptive | Equal | All matches | Last two | Pattern |
|---|---:|---:|---:|---:|---:|
| Eight first switches, then eight last | 22 | 32 | 27 | 21 | 23 |
| Eight last switches, then eight first | 21 | 32 | 26 | 20 | 22 |
| Alternating first and last | 23 | 32 | 26 | 32 | 21 |
| Alternating last and first | 22 | 32 | 32 | 32 | 21 |
| **Extra measurements** | **88** | **128** | **111** | **105** | **87** |

After the abrupt change, CJ needed three new solutions before
switching from all matches to the last two for task 12. On the
alternating sequences he chose the pattern for the final eight tasks.
All five methods solved every task and passed two new application
checks per solution, one on each side of the switch. Always following
the pattern beat adaptive selection by one measurement overall.
These four sequences were designed to exercise specific behaviors.
All hidden solutions used one of the two outer switches.

### What happens when a pattern breaks?

A [separate test](../tests/assessment_trials.py) tries all 24 orders
of the four switches, each repeated four times. Every switch appears
equally often. After each history the test forks a new task into all
four possible solutions. This includes the two inner switches. Each
method can change its question after each real report.

| Continuations | Adaptive | Equal | All matches |
|---|---:|---:|---:|
| 24 that continue the cycle | 36 | 48 | 48 |
| 72 that break the cycle | 168 | 144 | 144 |
| **Extra measurements across all 96** | **204** | **192** | **192** |

When each continuation gets equal weight, assuming the cycle will
continue costs 12 extra questions. A low replay score can reward
a coincidence. A useful next test is whether CJ can recognize when
the evidence for changing strategy is too weak.

### Computational cost

The [full journal case](../tests/assessment_limits.py) has 256 events,
eight alternatives, 19 distinct ways to divide them and 18 eligible
lessons. An audit of prediction 144 used 14,186,025 Fabric steps with
the [previous planner](https://github.com/Doughboyfressh/CJ-Universe/commit/56f93242dc6ba1b1151bfff6340957c466d8163d)
and 18,073,708 with policy evaluation. Rebuilding the same divisions
for each tree in an earlier prototype took 31,782,348 steps. Sharing
them across policies saves computation without putting any simulated
answer into memory.

These are synthetic numeric problems with exact reports and a
representable solution. The four human-defined policies now serve as
a baseline. With 20 comparable solutions, CJ can
[revise that baseline](revision.md). People still define the available
operations, question limits and measurement cost.
