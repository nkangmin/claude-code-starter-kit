"""Code-enforced safety for actions that move money or change real data (standard library only).

Dry run is the default. Going live needs live=True AND a typed confirmation, and every
action is checked against the caps before it runs:

    ap.add_argument("--live", action="store_true")
    gate = Gate(Limits(max_order="100", max_total="500", max_actions=5, per_seconds=60, max_diff="10"),
                live=ap.parse_args().live)
    gate.run(lambda: broker.send(order), notional=order.price * order.qty, diff=order.qty)

Money is Decimal, int or a string such as "19.99"; floats are rejected. `diff` is how much
the action changes (rows, units, position): pick one meaning per gate. One Gate counts for
one process; share it between threads, not between programs.

The confirmation is refused unless stdin is a terminal, so a pipe, cron job or agent shell
cannot type it. This guards against accidents, not against code or a person set on going live:
a pseudo-terminal (expect, script) can answer the prompt, and code can pass the test hook,
change a Gate's private fields or call the client without a Gate.
"""
import sys
import threading
import time
from collections import deque
from decimal import Context, Decimal, Inexact, InvalidOperation, Overflow, localcontext

PHRASE = "LIVE"


class LimitError(Exception):
    """Refused before anything was done."""


def amount(value, name="amount"):
    """value as a finite, non-negative Decimal; raises LimitError otherwise."""
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str)):
        raise LimitError("%s must be Decimal, int or str, not %s" % (name, type(value).__name__))
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise LimitError("%s is not a number: %r" % (name, value)) from None
    if not number.is_finite() or number < 0:
        raise LimitError("%s must be finite and not negative: %s" % (name, number))
    return number


def _ask_terminal(prompt):
    if sys.stdin is None or not sys.stdin.isatty():
        raise LimitError("live mode needs a person at a terminal; stdin is not one")
    return input(prompt)


class Limits:
    """Caps. All are required: there is no 'unlimited' default."""

    def __init__(self, *, max_order, max_total, max_actions, per_seconds, max_diff):
        self.max_order = amount(max_order, "max_order")
        self.max_total = amount(max_total, "max_total")
        self.max_diff = amount(max_diff, "max_diff")
        self.per_seconds = float(amount(per_seconds, "per_seconds"))
        if type(max_actions) is not int or max_actions < 0 or self.per_seconds <= 0:
            raise LimitError("max_actions must be an int >= 0 and per_seconds > 0")
        self.max_actions = max_actions


class Gate:
    def __init__(self, limits, live=False, clock=time.monotonic, *, unsafe_test_ask=None):
        """unsafe_test_ask replaces the terminal prompt. For tests only; never use it in real code."""
        if live is not True and live is not False:
            raise LimitError("live must be True or False, not %r" % (live,))  # "false" must not go live
        if live:
            try:
                typed = (unsafe_test_ask or _ask_terminal)("LIVE mode: real actions will run. Type %s to continue: " % PHRASE)
            except (EOFError, OSError):
                typed = None  # nobody there to type it
            if typed != PHRASE:
                raise LimitError("live mode was not confirmed")
        self.limits, self._live, self._clock = limits, live, clock
        self._lock, self._times, self._spent = threading.Lock(), deque(), Decimal(0)

    @property
    def live(self):
        return self._live

    def _reserve(self, notional, diff):
        cap = self.limits
        notional, diff = amount(notional, "notional"), amount(diff, "diff")
        if notional > cap.max_order:
            raise LimitError("notional %s is over max_order %s" % (notional, cap.max_order))
        if diff > cap.max_diff:
            raise LimitError("diff %s is over max_diff %s" % (diff, cap.max_diff))
        with self._lock:
            now = self._clock()
            while self._times and now - self._times[0] >= cap.per_seconds:
                self._times.popleft()
            if len(self._times) >= cap.max_actions:
                raise LimitError("more than %d actions in %s seconds" % (cap.max_actions, cap.per_seconds))
            # our own context: the caller's precision and rounding must not change the sum
            with localcontext(Context(prec=100, traps=[Inexact, InvalidOperation, Overflow])):
                try:
                    total = self._spent + notional
                except (Inexact, Overflow):
                    raise LimitError("total cannot be added exactly: %s + %s" % (self._spent, notional)) from None
            if total > cap.max_total:
                raise LimitError("total %s would pass max_total %s" % (total, cap.max_total))
            self._times.append(now)
            self._spent = total

    def run(self, action, *, notional, diff):
        """Checks the caps, then calls action() in live mode; returns None in a dry run.

        The budget is used up even if action() raises: the order may have gone through.
        """
        self._reserve(notional, diff)
        if not self.live:
            print("DRY RUN: not sent (notional=%s, diff=%s)" % (notional, diff))
            return None
        return action()
