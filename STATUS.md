# Status

**State:** done (2026-12-30)

**Tests:** `24 passed, 3 skipped in 2.23s` (`uv run pytest -q`, from a clean copy without the CMS data)

**Demo:** `uv run surveyrisk demo` (under 1 s, offline, shows recorded results)

| Criterion | Evidence |
|---|---|
| 1. Outcome | `test_harm_starts_at_level_g`, `test_fire_and_complaint_findings_do_not_count_as_inspection_harm`, `test_outcome_is_the_first_inspection_not_yet_shown` |
| 2. No look-ahead | `test_features_have_fixed_names_and_ignore_the_future`, `test_state_rates_count_only_the_latest_inspection` |
| 3. Held-out test | `test_published_result_can_be_repeated_on_the_real_homes`, `test_model_beats_every_simple_ranking_on_held_out_homes`, `test_a_shuffled_answer_gives_no_skill` |
| 4. Topics | `test_topic_counts_follow_the_2017_renaming`, figures in `results.json` |
| 5. Ranking command | `test_rank_orders_a_cms_archive`, `test_rank_can_keep_one_state`, `test_bad_input_is_explained` |
| 6. Demo | `test_demo_page_is_self_contained_and_says_what_it_shows`, `test_no_home_records_are_shipped` |

## Known gaps
- The data ends in 2019, so the ranking does not describe any home today.
- Most of the skill comes from the state. Inside one state the AUC is 0.60.
- The highest chances run too high (31% forecast, 27% seen in the top tenth).
- No home records are shipped. Three tests that check the published results against real homes are skipped until `surveyrisk train` has been run on the CMS archives. With the archives in place, all 27 tests passed on 2026-12-30.
- NBER's robots.txt asks automated tools to stay out. The archives were first fetched by script before that was noticed, so the download script was removed and the README asks for a manual download.
- No licence text was found on the NBER folders. The files are US government works.
