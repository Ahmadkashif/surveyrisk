# Spec: surveyrisk

## User
A quality consultant or a nursing home group with time to visit only some homes. They want to know which homes are most likely to have a harm-level citation at the next inspection, and what to look at there.

## Acceptance criteria
1. **Outcome.** A home counts as harm-level when its next standard health inspection has a citation with scope and severity G to L. Fire safety and complaint findings do not count. A home with no newer inspection is left out, not counted as clean.
2. **No look-ahead.** Inputs come only from one monthly file. The outcome comes from a later file.
3. **Held-out test.** The model is tuned on one year and tested once on the next, against four simple rankings, with an interval that resamples whole states.
4. **Topics.** Each home gets three likely citation topics, tested against naming the same three everywhere and against the home's own past.
5. **Ranking command.** `surveyrisk rank` gives a CSV with chance, main reasons and topics from a CMS monthly archive. Bad input gives a clear message and a non-zero exit code.
6. **Demo.** `surveyrisk demo` works offline in under 60 seconds. It shows the recorded test results, says they are recorded, scores a made-up home, and writes one self-contained page. No home records ship with the package.

## Out of scope
- Predicting when the next inspection happens.
- Reading inspection narratives.
- Judging today's homes: the public archive used here ends in 2019.
- Helping families choose a home.
