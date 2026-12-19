Covers: tests/changelog_notes.py
Covers: tests/listings.py
Covers: tests/kit_text.py
Covers: tests/profile_patches.py
Covers: tests/conftest.py

# tests

A small page: only the lines changes have written so far. The rest of the folder waits for the architecture pass.

## Helpers

- `since_0110`: in `changelog_notes.py`, the changelog's notes from `## Unreleased` down to `## 0.1.10`, so a test finds a ticket's note before and after a release moves it under its version.
- `entry`: in `changelog_notes.py`, one ticket's note in those notes: from the heading ending `(#<ticket>).` down to the next note's heading. Status's and doctor's Ctrl-C tests read their notes with it (#717).
- `updating`: in `changelog_notes.py`, the one "For projects updating" line of a ticket's note, as `entry` reads the note, refusing a note with none or more than one, as `test_vendor_kit_hooks.py` reads #333's and #1056's lines (#1085).
- `released`: in `changelog_notes.py`, the latest released version: the heading after `## Unreleased`, without a leading `v`, for a test that checks `VERSION` wasn't bumped (#736).
- `released_log`: in `changelog_notes.py`, the changelog as a release leaves it: a version's heading straight under `## Unreleased`, every note under it and `## Unreleased` empty, so a test checks a ticket's note is still found after a release (#1030).
- `past_the_profile`: in `profile_patches.py`, patches `issues.CC` and `profile.REPO` so `profile.parse` takes any `project.repo` with exactly one `/`, as before #327: a control character, a backtick, U+202E, an empty owner or name. Its one-`/` check still refuses `acme`, `acme/de/mo` and `""`. A test that checks what a later step does with an awkward repo uses it rather than patching either itself (#1045).
- `jq_prints`: in `listings.py`, the lines a skill's `gh api … --jq '…'` listing prints for one page of sample issues, by running its filter with `jq`: the fix tickets' listing and the "Known defects" issue's (#927).
- `_read`: in `kit_text.py`, a kit file's text, by its path from the kit's root (`conftest.py`'s `KIT`), for the tests that check what the kit's skills and docs say (#913).
- `_hooks_lines`: in `kit_text.py`, the lines that say which hooks `vendor update` replaces and keeps and what verify takes for the guard, each read through `_read` and asserted there once: `docs/install.md`'s "- The hooks:" line, #1056's changelog note's opening paragraph (through `changelog_notes.py`'s `entry`), and the architecture page's `vendor.verify` and `vendor._is_kit_hook` lines, as `test_vendor_kit_hooks.py` and `test_vendor_project_hooks.py` read them (#1086).
- `_flatten`: in `kit_text.py`, the text with every run of whitespace made one space, so a test reads a rule across its line breaks (#913).
- `_between`: in `kit_text.py`, the text after a start marker up to an end marker (or to the end), asserting the start is there (#913).
- `_planning`: in `kit_text.py`, `review-panel` §8, the planning review, up to the next heading, as written (#913).
- `_checker_section`: in `kit_text.py`, `planning-checker`'s `## ` section under a given heading, up to the next heading, flattened, asserting the heading is there, as `test_batch_current_draft.py` reads its inputs and reads (#1000).
- `_checker_section_text`: in `kit_text.py`, `planning-checker`'s `## ` section under a given heading, up to the next heading, as written, asserting the heading is there, which `_checker_section` flattens and `_checker_lead` reads, as `test_planning_checker.py` lists the reads' bullets (#1028).
- `_checker_lead`: in `kit_text.py`, the part of a `planning-checker` section after a given bold lead, as `_lead` reads it in the section as written, flattened: a bold-led paragraph with its list and any plain paragraphs after it, up to the next bold-led paragraph or the section's end, or a list item up to the next line at its indent or less (the next item, or the paragraph after the list), so a list's last item ends at its own last line. `test_planning_checker.py` and `test_checker_reads.py` read **The end check:**, **The breakdown check:**, the **ask** and **fix** marks and **The three kinds.** with it (#1028).
- `_checker_before_a_round`: in `kit_text.py`, `planning-checker`'s **Before a round:** read, its bullet under `## The reads`, flattened, as `_checker_lead` reads it, as `test_batch_current_draft.py`, `test_batch_dropped_finding.py` and `test_stale_batch_mark.py` read it (#1005).
- `_checker_last_read`: in `kit_text.py`, `planning-checker`'s **The last read:** read, the last bullet under `## The reads`, flattened, as `_checker_lead` reads it: from after its bold lead up to its own last line, ending "with its inputs and its rules.", never the section's closing paragraph after the list, "There is no other re-read.", as `test_checker_reads.py` and `test_planning_checker.py` read it (#1028).
- `_after_each_round`: in `kit_text.py`, `review-panel` §3, After each round, up to §4, as written, as `test_known_defects.py` reads the fixer's inputs (#931).
- `_review`: in `kit_text.py`, `build-ticket` §3, Review it, up to §4, as written, as `test_known_defects.py` and `test_attended_rule.py` read it (#930).
- `_entry`: in `kit_text.py`, the glossary's entry under a given `### ` heading, up to the next entry, as written, as `test_known_defects.py` and `test_rule_docs.py` read it (#930).
- `_lead`: in `kit_text.py`, the text after a given bold lead: the one paragraph it opens, with its list, up to the next bold-led paragraph (#913); or, only when no paragraph opens with it, the one list item (`- **<lead>`, at any indent) with the lines indented under it, up to the next item, paragraph or heading, as `test_known_defects.py` reads `build-ticket`'s items (#930). It asserts exactly one opens with it.
- `_spec_path`: in `kit_text.py`, `start`'s Spec path, steps 2 and 3, flattened, as `test_old_rule_read.py` reads it (#934).
- `_spec_step_3`: in `kit_text.py`, `start`'s Spec path, step 3 (the tickets), flattened, as `test_open_findings.py` and `test_batch_dropped_finding.py` read it (#1004).
- `_spec_step_3_text`: in `kit_text.py`, `start`'s Spec path, step 3, as written, which `_spec_step_3` flattens (#967).
- `_spec_step_4`: in `kit_text.py`, `start`'s Spec path, step 4 (commit what the session wrote), flattened: from `4. **Commit what the session wrote,**` up to step 5's number at a line's start, asserting the step is there once and step 5 follows it, as `test_planning_round_count.py`, `test_planning_counts.py` and `test_pull_request_asks_once.py` read it (#1022).
- `_breakdown_drafted`: in `kit_text.py`, step 3 before **The breakdown check,**: the breakdown as drafted, as written, as `test_breakdown_check.py` and `test_breakdown_first.py` read it (#967).
- `_breakdown_check`: in `kit_text.py`, step 3 from **The breakdown check,** to the step's end, as written, as `test_breakdown_check.py` and `test_breakdown_first.py` read it (#967).
- `_show_the_breakdown`: in `kit_text.py`, step 3's **Show the breakdown** paragraph and its question, after its bold lead, up to the bullet **A finding left open**, as written, as `test_breakdown_check.py` and `test_breakdown_first.py` read it (#967).
- `_step_3_carrying_on`: in `kit_text.py`, step 3's **A session that carries on** bullet, after its bold lead, up to the next bullet, flattened, as `test_breakdown_first.py` and `test_breakdown_old_order.py` read it (#1017).
- `_map_decision`: in `kit_text.py`, `start`'s Map path, step 4 (each decision), flattened, as `test_one_last_read.py` reads a map decision's re-read (#965).
- `_edit_the_spec_first`: in `kit_text.py`, `start`'s **Edit the spec first** choice, its bullet, flattened, as `test_edit_batch.py` reads it (#966).
- `_add_to_an_existing_issue`: in `kit_text.py`, `start`'s **Add to an existing issue**, up to the next heading, flattened, as `test_closing_open_finding.py` reads it (#1012).
- `_quick_ticket_step_1`: in `kit_text.py`, `start`'s Quick ticket path, step 1 (the draft, its end check, its batch and its one re-read, up to **Publish it**'s question), flattened, asserting the path has steps 1 and 2, as `test_quick_ticket_batch.py` reads it (#969).
- `_sorting`: in `kit_text.py`, `start` §5, Sorting new issues, up to §6, flattened, as `test_quick_ticket_batch.py` reads it (#969).
- `_in_order`: in `kit_text.py`, asserts each of given words is in a text, after the one before it, as `test_edit_batch.py`, `test_add_edit_order.py` and `test_breakdown_first.py` check an order (#966; shared by #1013 and #967).
- `_bullet`: in `kit_text.py`, a flattened text's bullet opening with a given bold lead, up to the next bullet, asserting exactly one opens with it (#934). Flattened text keeps no list's end, so a list's last bullet runs on to the end of the text: read a `planning-checker` list's last bullet with `_checker_lead` (#1028).
- `_held_back_row`: in `kit_text.py`, `start`'s one "Carrying on" row for a held-back build ticket, as written (#934).
- `_sentence`: in `kit_text.py`, the one sentence of a flattened text that has given words, asserting exactly one does, as `test_decided_for_you.py` reads a rule (#963).
- `_sentences`: in `kit_text.py`, a flattened text's sentences, in order, split as `_sentence` splits them, as `test_batch_clean_records.py` reads every sentence restating a clean round (#998).
- `_planning_para`: in `kit_text.py`, `review-panel` §8's part after a given bold lead, as `_lead` reads it, flattened, as `test_the_batch.py` and `test_batch_clean_records.py` read §8 (#998).
- `_carrying_on`: in `kit_text.py`, §8 **The count across sessions**' one sentence on what a session that carries on asks in its batch, as `test_batch_across_sessions.py` and `test_batch_dropped_finding.py` read it (#1004).
- `ID`: in `kit_text.py`, a waiting finding's id as the batch's post names it, `round <n>, finding <k>`, as `test_batch_across_sessions.py` and `test_batch_dropped_finding.py` read it (#1004).
- `_start_questions`: in `kit_text.py`, `start`'s "Decision questions", from its bold lead up to the next heading, as written, as `test_decided_for_you.py` and `test_the_batch.py` read it (#964).
- `_start_questions_intro`: in `kit_text.py`, `start`'s "Decision questions" after its bold lead, up to its first list item, as written, as `test_decided_for_you.py` and `test_the_batch.py` read it (#964).
- `_flow_questions`: in `kit_text.py`, the flow's "Decision questions", up to the next heading, as written (#963).
- `_flow_bullet`: in `kit_text.py`, the bullet of the flow's "Decision questions" opening with a given bold lead, flattened, up to the next bullet, as `_bullet` reads it, as `test_pull_request_last_rounds.py` reads the flow's **Each read's fixes**, **What's left** and **Not the planning review** (#1009).
- `_flow_questions_intro`: in `kit_text.py`, the flow's "Decision questions", its first paragraph, up to the first blank line, as written, as `test_decided_for_you.py` and `test_the_batch.py` read it (#964).
- `_entry_what`: in `kit_text.py`, a glossary entry's explanation, before its "**Why it matters to you:**" line, as written, asserting the line is there, as `test_decided_for_you.py` and `test_the_batch.py` read it (#964).
- `WHY`: in `kit_text.py`, the glossary's "**Why it matters to you:**" line, as written, which `_entry_what` and `test_glossary.py` read an entry by (#964).
- `_flow_step`: in `kit_text.py`, step `n` of the flow's numbered section `section` (`docs/flow.md`'s `## <section>. ` heading, up to the next `## ` line), flattened: from after its number up to the next step's number at a line's start (`<n+1>. `), or up to the first unindented paragraph after a blank line, so a section's last step ends at its own last paragraph, its indented ones kept. It asserts the section and the step are there: `flow has no §<section>`, `flow §<section> has no step <n>`. `test_decided_for_you.py` reads the flow's §1 step 5 and §2 step 1 with it (#992).
- `stub_git`: in `conftest.py`, a PATH whose first folder holds only an executable `git` running a shell body given as text, for a test that needs `git` to hang, fail or print something; `shebang` sets its first line (`#!/bin/sh` by default), and `rest_of_path=False` leaves the stub's folder alone on the PATH. The vendor tests, `test_cant_decide_planning.py` and `test_doctor_architecture.py` use it rather than writing their own (#1101).
- `run_vendor`: in `conftest.py`, `workflow vendor <args> --project <project>` run in the test's process (`cli.main`), returning its exit code; the vendor tests run `vendor` through it (#1101).
