"""#1017: a breakdown begun under the old order keeps every round's answers when
carried on (spec #956, "The breakdown"; ADR 0003's Consequences: planning that
is open follows the new rule from its next round).

Before #967, the breakdown check ran after **Agree these**, and each of its
reads had one post on the spec's issue: the post of the round that followed the
read, holding that round's answers, or with no round, the read's own comment
with only its fixes. A re-read's post often followed. A breakdown begun then and
carried on now must start from the last read's post, redrafted as every round's
answers and fixes posted in or after the last "Breakdown check" post say, so none is
dropped. Read as a text contract on `start`'s Spec step 3, **A session that
carries on**, through `tests/kit_text.py`'s shared readers (seam 1).
"""

from changelog_notes import entry
from kit_text import (
    _between,
    _breakdown_check,
    _flatten,
    _in_order,
    _sentence,
    _show_the_breakdown,
    _spec_step_3,
    _step_3_carrying_on,
)

OLD = "under the old order"


def _old_order() -> str:
    return _sentence(_step_3_carrying_on(), OLD)


def test_the_old_order_case_sits_between_the_check_s_post_and_no_check_post():
    # It is read after the new order's case, which it overrides ("instead"),
    # and before the case with no "Breakdown check" post.
    p = _step_3_carrying_on()
    _in_order(p, 'with a "Breakdown check" post', OLD, 'With no "Breakdown check" post')
    assert OLD in _flatten(_breakdown_check())


def test_an_old_order_check_post_holding_its_round_s_answers_keeps_them():
    # Case 1 (round 1 of #1016, finding 12): the "Breakdown check" post holds
    # its round's answers, so it was made after **Agree these**.
    s = _old_order()
    assert "after **Agree these**" in s, s
    _in_order(
        s,
        "holds its round's answers",
        "start instead from the breakdown in the last read's post",
        "redrafted as every round's answers and fixes",
        'posted in or after that "Breakdown check" post',
    )


def test_an_old_order_check_post_with_no_round_and_a_re_read_after_it_keeps_the_re_read_s():
    # Case 2 (round 2 of #1016, finding 10): the "Breakdown check" post holds
    # no round, only its fixes, and a re-read's post follows it with its own
    # fixes and a round's answer. The re-read's post alone marks it old, and
    # being the last read's, it is where the session starts.
    s = _old_order()
    _in_order(s, "holds its round's answers or a later read's post of the breakdown", "follows it")
    assert "(its re-read)" in s, s
    _in_order(s, "the last read's post", "every round's answers and fixes", "in or after")
    # Worded without the old post's quoted heading (#967's step-3 tests refuse it).
    assert '"Breakdown re-read"' not in _spec_step_3()


def test_the_old_order_case_reads_the_last_breakdown_check_post():
    # Round 1 of #1017, finding 6: carried on and changed at **Agree these**
    # under the old order, a breakdown has two "Breakdown check" posts, the
    # second reading the owner's change. The last one is told old or new, and
    # the redraft takes the answers and fixes posted in or after that one, so
    # the first's round answer never undoes the owner's change.
    s = _old_order()
    assert s.startswith('The last "Breakdown check" post was made under the old order'), s
    assert 'posted in or after that "Breakdown check" post' in s, s
    assert 'posted in or after the "Breakdown check" post' not in s, s


def test_the_new_order_case_starts_from_the_last_breakdown_check_post():
    # Round 2 of #1017, finding 5: with two "Breakdown check" posts, the last
    # one new-order, the new order's case starts from the breakdown in the
    # last, never the first's, so the owner's change at **Agree these**, read
    # only by the second, is kept.
    s = _sentence(_step_3_carrying_on(), 'with a "Breakdown check" post')
    assert s.startswith("Without one"), s
    assert 'start from the breakdown in it (with more than one, the last)' in s, s


def test_the_case_after_the_old_order_s_names_the_post_it_lacks():
    # Round 1 of #1017, finding 7: after the old-order sentence, a bare
    # "neither" could pair with its two marks (a round's answers, a later
    # read's post) and send a new-order "Breakdown check" post with no answers
    # yet to a fresh check. The last case names the post it lacks.
    p = _step_3_carrying_on()
    assert "With neither" not in p, p
    s = _sentence(p, 'With no "Breakdown check" post')
    assert s == 'With no "Breakdown check" post, run the breakdown check on the drafted breakdown.', s


def test_carried_on_from_the_old_order_it_is_shown_and_agreed_as_the_new_order_is():
    s = _old_order()
    _in_order(s, "redrafted as every round's answers", "then show it and ask **Agree these** as above")
    assert "**Agree these (Recommended)**" in _flatten(_show_the_breakdown())


def test_the_changelog_names_the_tests_and_the_words_read_on_start_s_paths():
    e = entry("#1017")
    assert "tests/test_breakdown_old_order.py" in e
    w = _between(e, "- **Words read:**", "\n- ")
    assert "a quick ticket" in w and "a spec" in w, w
    assert "building a ticket" in w and "a run" in w, w
    assert "`start`" in w, w
