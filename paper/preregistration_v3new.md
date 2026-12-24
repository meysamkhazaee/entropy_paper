# Pre-registration, addendum 10: fourth held-out set, "V3-new" (part A written 2026-12-24, before any trace of these bugs exists)

**Why.** All three held-out sets (V1-test, V2-fresh, BugsInPy) have been used and their results are known. A revised model may use them as development data,
but then needs bugs that nobody has looked at.

**Population** (`paper/v3new_population.json`, 237 bugs, Defects4J 3.0.1, all active bugs of the four projects never used so far):
Collections 28, JacksonDatabind 110, JacksonXml 6, Jsoup 93. No project occurs in Dev, V1-test, V2-fresh or BugsInPy.

**Data.** Same instrumenter, options, fault mapping and exclusion rules as V2-fresh. Bugs that fail to trace, have no failing test, no usable fault label or
no candidate point are excluded and listed.

**Rules.** The features of these bugs are loaded only after part B (methods, settings, hypotheses) and the frozen models are committed. Until then only
the number of finished traces and error messages of the tracing are looked at. The set is evaluated once and the result is reported whatever it is.
