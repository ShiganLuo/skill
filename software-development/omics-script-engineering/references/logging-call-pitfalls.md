# Logging-call and pandas needle pitfalls

Moved out of SKILL.md (size budget). Verified lessons.

## Logging calls with f-strings

Never pass extra positional args to a logging call whose message is an
f-string: logging lazily evaluates `msg % args`, finds no %-placeholders,
and raises `TypeError: not all arguments converted during string
formatting`. The resulting `--- Logging error ---` traceback (repeated
once per handler) is logging's own handleError, NOT a crash — execution
continues while the intended warning text is silently lost — but the
traceback's `Message:` and `Arguments:` lines carry that text verbatim:
reassemble and READ them when triaging, because the swallowed warning
often names the exact value (an unresolved sentinel, a mismatched key)
that breaks a downstream run. An f-string message takes NO extra args
(merge sentences via implicit string concatenation); %-style placeholders
take the args. After fixing one site, sweep siblings mechanically with an
AST walk (Call nodes whose func is a logging method, first arg a
JoinedStr, len(args) > 1) — grep cannot see the multi-line call shape.

## pandas `Series.str.contains` needles

`Series.str.contains` treats the needle as a REGEX by default —
user-supplied values containing `(`, `+`, `.` silently fail to match; pass
`regex=False` unless regex is intended.
