"""#896: the planning review blocks only on six kinds of finding (ADR 0003,
item 1; parent #363), read as a text contract on `review-panel` §8, the
Correctness reviewer's file, the flow (§1, §2 and "Decision questions") and the
guided start's Spec and Map steps, by heading and bold lead as
`tests/test_end_check.py` reads its text: each test checks what a part says,
not its exact wording, so a later rewording that keeps the rule passes."""

import re

from changelog_notes import entry
from conftest import KIT

PANEL = "skills/review-panel/SKILL.md"
REVIEWER = "agents/correctness-reviewer.md"

# Each kind by words only it uses, so a kind listed twice, or left out, shows.
KINDS = {
    "an owner's answer": r"an owner's answer dropped, changed in meaning, or made up",
    "a wrong fact": r"\ba wrong fact\b",
    "a contradiction": r"\ba contradiction, inside the document or with the project's written decisions and rules\b",
    "a safety problem": r"\ba safety problem, a breach of one of the project's safety rules among them\b",
    "a plan that can't work": r"\ba plan that can't work as written\b",
    "a lost protection": r"\bthe loss of a protection the system has today\b",
}


def _read(rel: str) -> str:
    return (KIT / rel).read_text(encoding="utf-8")


def _flatten(text: str) -> str:
    return " ".join(text.split())


def _between(text: str, start: str, end: str) -> str:
    assert start in text, f"has {start!r}"
    return text.split(start, 1)[1].split(end, 1)[0]


def _planning() -> str:
    """`review-panel` §8, up to the next heading, as written."""
    return _between(_read(PANEL), ". The planning review\n", "\n## ")


def _lead(text: str, lead: str) -> str:
    """The paragraph (with its list) that opens with the bold `lead`, up to the next bold-led paragraph;
    or, when no paragraph does, the list item `- **lead`, with its indented lines, up to the next
    item or paragraph (#901)."""
    start = f"\n**{lead}"
    if start not in text:
        item = f"\n- **{lead}"
        assert text.count(item) == 1, f"one paragraph or list item opens with **{lead}"
        return re.split(r"\n(?=- )|\n\n(?=\S)", text.split(item, 1)[1], maxsplit=1)[0]
    assert text.count(start) == 1, f"one paragraph opens with **{lead}"
    return text.split(start, 1)[1].split("\n\n**", 1)[0]


def _brief(name: str) -> str:
    """One reviewer's bullet under §8's **The reviewers**, flattened."""
    reviewers = _lead(_planning(), "The reviewers")
    found = [b for b in re.split(r"\n- ", reviewers) if b.startswith(f"**{name}:**")]
    assert len(found) == 1, f"one **{name}:** brief"
    return _flatten(found[0])


# --- review-panel §8: what blocks ---------------------------------------------


def test_section_8_lists_the_six_kinds_each_once():
    blocks = _lead(_planning(), "What blocks")
    items = re.findall(r"^\s*\d+\. (.+)$", blocks, re.M)
    assert len(items) == 6, items
    flat = _flatten(blocks)
    whole = _flatten(_planning())
    for kind, words in KINDS.items():
        assert len(re.findall(words, flat)) == 1, kind
        assert len(re.findall(words, whole)) == 1, f"{kind}: listed once in §8"
    # The contradiction's written decisions and rules, as the ticket names them.
    assert "(its ADRs, glossary, architecture documents and `rules.md`)" in flat


def test_any_other_finding_or_one_quoting_no_lines_is_a_note():
    flat = _flatten(_lead(_planning(), "What blocks"))
    assert "quoting the lines it rests on" in flat
    assert re.search(r"Any other finding is a \*\*note\*\*: wording, a citation, an edge case the plan works without", flat)
    assert re.search(r"A finding that quotes no lines is a note", flat)


def test_the_reviewer_assigns_the_kind_and_the_session_cannot_change_it():
    flat = _flatten(_lead(_planning(), "What blocks"))
    assert "The reviewer assigns the kind" in flat
    assert "the session never moves a finding from a kind to a note" in flat
    # Its disagreement goes beside the finding, where the round is reported, and the finding still counts.
    s = [x for x in re.split(r"(?<=[.])\s+", flat) if "beside the finding" in x]
    assert len(s) == 1, s
    assert "the pull request's body" in s[0] and "the spec's handover" in s[0]
    assert "the finding still counts" in s[0]


def test_a_round_is_clean_when_it_has_no_finding_of_the_six_kinds_in_every_planning_review():
    flat = _flatten(_lead(_planning(), "What blocks"))
    assert "A round is clean when it has no finding of the six kinds" in flat
    for review in ("a spec's draft", "a map decision's pull request",
                   "a spec session's pull request of ADRs, glossary or architecture lines"):
        assert review in flat, review
    rounds = _flatten(_lead(_planning(), "Rounds:"))
    assert "until a round is clean" in rounds and "**What blocks**" in rounds


def test_section_8_says_which_rules_are_the_projects_safety_rules():
    _assert_the_safety_rules(_flatten(_lead(_planning(), "The project's safety rules")))


def test_the_correctness_reviewer_says_the_same_where_it_names_them():
    text = _read(REVIEWER)
    item = _flatten(_between(text, "4. **The project's safety rules", "\n5. "))
    _assert_the_safety_rules(item)


def _assert_the_safety_rules(flat: str):
    assert "`project.rules`" in flat
    assert "under a heading that names safety, security or what must not break" in flat
    assert '("Safety rules", "Security", "Must not break")' in flat
    assert "`profile.md`'s sensitive-data and secrets sections" in flat
    assert "need not be about safety in the narrow sense" in flat
    assert "a rule about money, stored data, a public interface, approved wording or a legal duty is one when the project lists it there" in flat
    assert "A rule listed elsewhere is not one, however firmly it is written" in flat
    assert "a project that lists none has none" in flat
    assert "A safety problem is wider than the list" in flat
    assert "a reviewer still reports one that no listed rule names" in flat


def test_a_rounds_report_names_the_headings_it_took_or_that_it_found_none():
    flat = _flatten(_lead(_planning(), "The project's safety rules"))
    s = [x for x in re.split(r"(?<=[.])\s+", flat) if "headings it took" in x]
    assert len(s) == 1, s
    assert "Each round's report" in s[0] and "or that it found none" in s[0]
    assert "which headings it took as the project's safety rules" in _brief("Correctness")


def test_both_briefs_ask_for_the_kind_and_the_quoted_lines():
    for name in ("Correctness", "Spec"):
        brief = _brief(name)
        assert re.search(r"marks? each finding with its kind \(\*\*What blocks\*\*\)", brief), name
        assert "quotes the lines it rests on" in brief, name


def test_the_records_say_not_clean_only_for_a_finding_of_the_six_kinds():
    records = _flatten(_lead(_planning(), "Records:"))
    assert "when the round found something to fix" not in _flatten(_planning())
    assert "`--not-clean`, for either record, only when the round has a finding of the six kinds" in records
    # Its form doesn't change: the same two commands, `--clean` in each.
    assert records.count("WF review-record --kind ") >= 4 and "--clean" in records


def test_notes_are_made_or_listed_and_never_sent_to_the_owner():
    fixes = _flatten(_lead(_planning(), "Fixes:"))
    assert "A note never sends a question to the owner" in fixes
    assert "makes the notes that are a plain correction together with the round's other fixes" in fixes
    assert "lists the rest in the handover or the pull request's body" in fixes
    # Fixes of blocking findings stay as they were.
    assert "A fix that would change what a decision means is put to the owner as a question first" in fixes


def test_the_fixes_the_session_makes_itself_are_of_the_six_kinds_not_notes():
    # Its first sentence fixes the six kinds; notes go by their own sentences, never to the owner.
    fixes = _flatten(_lead(_planning(), "Fixes:"))
    first = re.split(r"(?<=[.])\s+", fixes, maxsplit=1)[0]
    assert "six kinds" in first and "fixes wording, facts and omissions" in first, first


def test_flow_1_fixes_the_six_kinds_and_leaves_notes_to_section_8():
    # A note whose fix would change a decision is listed (§8), never fixed and put to the owner.
    s1 = _flow_part("\n## 1. ", "\n**Checklist:**")
    step5 = s1.split("5. **Review it**", 1)[1].split(" 6. ", 1)[0]
    assert "fix what it finds" not in step5
    assert re.search(r"fix(?:ing)? its six kinds of finding", step5), step5
    assert "notes as §8 says" in step5
    # §2 reviews as §1's step does, so a spec's notes go the same way.
    s2 = _flow_part("\n## 2. ", "\n**Checklist:**")
    step1 = s2.split("1. Settle the idea", 1)[1].split(" 2. Follow `to-tickets`", 1)[0]
    assert "as §1 step 5 does" in step1


# --- the flow and the guided start say the same --------------------------------


def _flow_part(start: str, end: str) -> str:
    return _flatten(_between(_read("docs/flow.md"), start, end))


def _says_the_rule(flat: str, where: str):
    assert "six kinds" in flat, f"{where} names the six kinds"
    for nothing in ("finds nothing", "found nothing", "nothing is found"):
        assert not re.search(rf"clean[^.]*{nothing}|{nothing}[^.]*clean", flat), f"{where}: {nothing}"


def test_flow_1_2_and_decision_questions_name_the_same_rule():
    s1 = _flow_part("\n## 1. ", "\n**Checklist:**")
    step5 = s1.split("5. **Review it**", 1)[1].split(" 6. ", 1)[0]
    _says_the_rule(step5, "flow §1 step 5")
    s2 = _flow_part("\n## 2. ", "\n**Checklist:**")
    step1 = s2.split("1. Settle the idea", 1)[1].split(" 2. Follow `to-tickets`", 1)[0]
    _says_the_rule(step1, "flow §2 step 1")
    dq = _flow_part("\n## Decision questions\n", "\n## ")
    bullet = dq.split("**Not the planning review.**", 1)[1]
    _says_the_rule(bullet, "Decision questions")
    assert "A note never sends a question to the owner" in bullet


def test_the_guided_start_names_the_same_rule_on_its_spec_and_map_paths():
    text = _read("skills/start/SKILL.md")
    spec = [l for l in text.splitlines() if "Review the draft before publishing it" in l]
    assert len(spec) == 1, spec
    _says_the_rule(_flatten(spec[0]), "start's Spec path")
    decision = [l for l in text.splitlines() if l.startswith("4. **Each decision,**")]
    assert len(decision) == 1, decision
    _says_the_rule(_flatten(decision[0]), "start's Map path")


# --- the glossary and the changelog -----------------------------------------------


def test_the_glossary_says_what_safety_rules_are():
    text = _read("docs/glossary.md")
    body = _between(text, "\n### Safety rules\n", "\n### ")
    what = _flatten(body.split("**Why it matters to you:**", 1)[0])
    assert "must not break" in what
    assert "Safety rules" in what or "Security" in what
    assert "[profile](#profile)" in what
    assert "elsewhere" in body  # a rule listed elsewhere is not one


def test_the_glossary_names_profile_md_for_the_sensitive_data_and_secrets():
    # §8 takes `profile.md`'s sections; the Profile entry it links names only `profile.toml`.
    body = _flatten(_between(_read("docs/glossary.md"), "\n### Safety rules\n", "\n### "))
    what = body.split("**Why it matters to you:**", 1)[0]
    s = [x for x in re.split(r"(?<=[.])\s+", what) if "secrets" in x]
    assert len(s) == 1 and "`profile.md`" in s[0] and "[profile](#profile)" in s[0], s


def test_the_glossary_says_a_rule_listed_elsewhere_is_no_safety_rule_not_that_it_does_not_count():
    # A rule under "Conventions" still blocks as a contradiction (§8, kind 3):
    # it isn't a safety rule, but reviews still hold plans to it.
    body = _flatten(_between(_read("docs/glossary.md"), "\n### Safety rules\n", "\n### "))
    why = body.split("**Why it matters to you:**", 1)[1]
    assert "listed elsewhere aren't safety rules" in why
    assert "don't count" not in body and "doesn't count" not in body


def test_the_changelog_notes_it_under_unreleased():
    note = entry("#896")
    head = note.split("\n", 1)[0]
    assert "six kinds" in head
    for words in ("note", "safety rules", "next round", "keep their result",
                  "tests/test_planning_six_kinds.py"):
        assert words in note, words
    text = _read("CHANGELOG.md")
    assert text.index("## Unreleased") < text.index("(#896).") < text.index("\n## 0.1.23")
