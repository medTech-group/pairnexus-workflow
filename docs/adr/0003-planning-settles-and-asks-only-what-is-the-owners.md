# Planning settles and asks only what is the owner's: a planning review blocks on six kinds of finding and ends in three rounds, questions stop at the draft, and a review files a ticket only above a floor

Planning asks the owner what is theirs to decide and decides the rest in the open. A planning review ends, and what it leaves open holds back only the tickets it names. A build review files a ticket for a problem outside its change only when the problem is serious. The kit names no topic of any one project in these rules: what a project must never break comes from its own rule documents.

**The planning review**

1. **Six kinds of finding block,** each quoting the lines it rests on: an owner's answer dropped or changed in meaning; a wrong fact about the code or the system; a contradiction inside the document or with an ADR or the glossary; a breach of a rule the project's rule documents mark as one that must not break; a plan that can't work as written; and the loss of a protection the system has today. The reviewer names the kind, never the session that wrote the document. Every other finding is a note: an uncovered edge case, a citation, wording.
2. **Round 1 reads the whole document; later rounds read what changed since the last round and what it cites.** A document gets at most the profile's `run.review_rounds`, counted once for its whole life, and an edit after publishing gets one round on its change. A fix that removes or tightens text is preferred to one that adds a rule, and a fix never removes a case a must-not-break rule covers.
3. **A spec is published with its open blocking findings listed,** each naming the acceptance criterion it touches. A build ticket waits only when an open finding names one of its criteria, held as the breakdown check holds a ticket today. "No clean review" stops being a warning on every ticket of the spec.
4. **A spec that touches a must-not-break rule** (the planning checker or a reviewer names the rule; once named, the session can't take the mark off) gets a whole-document read for those rules in every round. Its rounds go on until one has no blocking finding, and after five the owner chooses. All its tickets wait until then.

**Questions**

5. **Once a draft exists, there are no more rounds of questions.** A question a check, a review or an edit raises is decided by the session and listed under "Decided for you", with what it rests on. The owner is asked, in one batch before publishing, only when it contradicts words they typed, touches a must-not-break rule, or is the owner's to decide and has no basis for a recommendation. The re-reads go. The breakdown check runs before the owner sees the breakdown, and fixes what it finds, so the owner agrees once.
6. **The interview asks only what is the owner's.** That is a fact only the owner has, or a choice that is open (nothing already settles it), a matter of judgement (two reasonable owners could choose differently) and reaches beyond the code: it changes what the project does or promises for whoever relies on it, commits something outside the code (money, a licence, a deadline, a public statement), is costly to reverse (stored data, a published interface, a service the project will depend on), touches a must-not-break rule, or is on the project's own list of things to always ask about. A choice that will come up case after case is asked once as a principle ("when it can't be sure, which way does it fail?"). The session decides everything else and lists it under "Decided for you", as a quick ticket does, and the check before each round reads that list too.

**Tickets a build review files**

7. **A floor.** A defect outside the change becomes a ticket only when it has a reproducer and is a security or safety problem, a breach of a must-not-break rule, lost or exposed data, or a broken or flaky test or required check. A part split out of the change stays a ticket, as ADR 0002 says. Anything lesser is a row in the pull request's findings table and a line on the project's one "Known defects" issue. A pull request that builds a ticket a review filed files only split-out parts and tickets for security and must-not-break problems.
8. **Tickets already filed** are marked once against the floor by the owner: kept, or moved to "Known defects" and closed.

**Keeping it in check**

9. **Each spec reports the owner's experience,** worked out by the CLI from the posts: questions asked in the interview and after the draft, minutes from the first question to the spec, review rounds and size. It also counts what went wrong later: "Decided for you" lines reversed, builds stopped by a defect in the spec, and tickets that correct built work.
10. **A test fails when the words a session reads on a path go up.** The guided start is later split by path, so a session reads only the path it takes.
11. **A spec's citations of answers go in one index at its end,** not in its sentences.

We decided this because the owner and other users found planning too long and repetitive, and the record agrees. In about 2,250 issues and pull requests and 9,900 comments from four projects built with the kit, the first interview stayed at about 21 answers, while 68% of a spec's answers came after it, from the checks, the planning review and edits. The owner accepted the recommendation in about 98% of answers, and about half of the sampled questions were details the session could have decided. Of 569 planning-review rounds on 28 specs, none of any spec's first four was clean and no more than 17% were clean after fifty. Every round read a different body, and at least 82% of the findings from round 4 on were about text added after the review began. Tickets built from a spec whose last round was clean went no better than those built from one that wasn't, and every build that stopped on a spec's defect was on a spec whose last round was clean. Reviews filed 45% of all build tickets, and chains of a fix reviewed into another fix ran ten deep. The kit's skills grew from 51,000 to 88,000 words in 18 days. Build reviews under ADR 0002 do settle (a mean of 3.4 reviews a pull request, from 6.1), so that rule stays as it is.

Three reviews of the first draft of this decision changed it. A project with safety rules still found real problems in late rounds, so item 4 keeps its rounds going. The owner's acceptance of nearly every recommendation, sometimes of a choice and later of its opposite, shows the owner is not the check, so the checker reads "Decided for you". An owner's list of review-filed tickets to sort would have run to more than a hundred a week, so the floor is a rule.

## Considered Options

- **Every finding blocks a planning round, until one is clean** (the rule before this, ADR 0001's and ADR 0002's last word on planning): rounds didn't end, and "clean" didn't tell a good spec from a bad one.
- **Two rounds for every spec:** rejected. In specs under safety rules, about a third of the questions a review raised came from round 3 or later.
- **A count of questions the interview may not pass, or a size a spec may not pass:** rejected. Fewer questions and item 9's counts do the same with no new rule, and a size limit invites splitting a spec to get round it.
- **Review-filed tickets wait for the owner to sort them:** rejected, as ADR 0001 rejected a pile of issues to sort.
- **A cap on build reviews:** rejected. It would stop mostly pull requests under safety rules, whose late reviews found real problems.
- **Stricter planning by area:** rejected. A spec has no files yet, so it has no area; item 4 goes by the rule a spec touches.
- **Every rule stated in one file, with skills pointing to it:** rejected. `CONTRIBUTING.md` keeps a skill's instructions where they act.

## Consequences

- This changes ADR 0001 in two places. Planning reviews no longer count every finding (#363 closes with item 1). A lesser defect outside the change no longer becomes a ready build ticket: it goes on the "Known defects" issue. A security or safety problem already on the base branch still goes to the owner, as ADR 0001 says.
- It takes back parts of what specs #433 and #436 built: the re-reads, and the rounds of questions the end check and the breakdown check send after a draft. The check before each round and the end check stay.
- The reproducer rule, the build-review loop, the merge rule and posting each round's answers word for word stay as they are.
- It arrives with a project's kit update, with no setting; the list of things to always ask about is empty unless a project fills it. Planning that is open across the update follows the new rule from its next round, and records posted before it keep their own result.
- Items 1 to 4, 7 and 10's test come first, as build tickets with nothing left to decide. Items 5, 6 and 9 are then planned under items 1 to 4, which is their first use. The split of the guided start and item 11 come last.
- Open specs #682, #505 and #412, and tickets #388, #745, #748 and #750, are read again against this before they are built.
- Two items are proved in use. For item 4, a project's first specs under a must-not-break rule also get one whole-document round under the old rule; a blocking finding it makes that the new rounds missed widens item 1. For item 6, the kit's examples and tests come from several kinds of project (a library, a command-line tool, a data pipeline, a game), and when more than one in ten "Decided for you" lines is later reversed, what the interview asks widens.
- Not covered: a build that stops because an experiment misses its target, which no review of a spec catches; and people new to building, for whom the record holds nothing.
