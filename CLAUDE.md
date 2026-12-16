# Entropy / fault-localization paper

- Read `WORKLOG.md` first: goal, data splits, results so far, how to run things, pitfalls.
- After every piece of work, add an entry to its change log (section 7) and update the sections it changes, including
  negative results. Same commit as the work, when the owner asks for a commit.
- Never tune on test data: develop on the dev split, freeze and commit, then evaluate once.
- Run heavy jobs inside the capped slice (`WORKLOG.md`, section 4).
