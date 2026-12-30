# surveyrisk

People who help nursing homes prepare for inspections cannot visit every home. This tool ranks homes by the chance that the next government inspection finds residents were harmed, and says why each home ranks where it does.

![The demo page: a slider for how many homes you can visit, and how many harm-level homes that reaches](demo/screenshot.png)

## Quick start

```sh
uv run surveyrisk demo                                            # recorded results and a made-up home, writes demo/index.html
uv run surveyrisk rank --archive FILE.zip --state OH --top 10    # ranked homes with reasons and likely topics
```

The demo works offline. `rank` needs a CMS monthly archive (2015 to 2019 layout), which you download yourself. No home records are in this repo. See [Repeat the training](#repeat-the-training) for the files.

## How it works

1. Read one monthly public file and build 24 facts per home: past citations, harm found before, complaints, fines, star ratings, size, ownership, and how often the state cites harm.
2. A logistic model turns them into a chance of a harm-level citation (scope and severity G to L) at the next standard inspection. The weights are in a readable JSON file, and each home's score splits exactly into its reasons.
3. Eight small models name the three topics most likely to be cited.

A boosted tree model was also tried. It did worse on the tuning year, so the simpler model was kept.

## Measured results

Fitted on 40,355 home-years from files up to October 2017 and their outcomes up to September 2018. The penalty setting was tuned on the last of those years. Tested once on 14,367 homes as known in September 2018, using the next inspection published by October 2019. 1,513 of them (10.5%) had a harm-level citation.

| Ranking by | Harm-level homes found in the top 10% | Average precision | AUC | AUC inside a state |
|---|---|---|---|---|
| **surveyrisk** | 25.2% | 0.220 | 0.696 | 0.600 |
| State rate alone | 21.2% | 0.192 | 0.669 | 0.500 |
| Harm found before | 18.9% | 0.141 | 0.586 | 0.553 |
| Most citations last time | 17.9% | 0.152 | 0.608 | 0.571 |
| Fewest inspection stars | 14.9% | 0.127 | 0.574 | 0.576 |

- The gain in average precision over the state rate has a 95% interval of 0.022 to 0.048, resampling whole states.
- **Most of the skill is the state.** Inside one state the model puts the right home first 60% of the time, where 50% is a coin toss. That is a weak signal.
- The riskiest tenth of homes was given 31% on average, and 27% were cited. The top scores run too high.
- Brier score 0.0896, against 0.0942 for giving every home the same chance.
- Topics: 66% of the three named topics were cited, against 62% from the home's own past and 62% from naming the same three everywhere.

## Limits

- The data ends in 2019. This shows a method. It does not describe any home today.
- It predicts what inspectors cite, not how good the care is. States differ widely, and this data cannot say how much is care and how much is how strictly inspectors cite.
- 1,244 of 15,611 homes had no newer inspection in the later file and were left out of the test.
- CMS regrouped its citation topics in November 2017. The tool maps old groups to new ones by name, which is not exact.
- Not legal, tax or medical advice, and not a guide to choosing a home.

## Repeat the training

Download these five files in a browser and save them in `data/raw/` under the names shown. NBER asks automated tools to stay out, so there is no download script.

| Save as | Folder (take the file named `application%2Fzip...`) |
|---|---|
| `cms_2015_10.zip` | https://data.nber.org/compare/nursing-home/2015/10/ |
| `cms_2016_10.zip` | https://data.nber.org/compare/nursing-home/2016/10/ |
| `cms_2017_10.zip` | https://data.nber.org/compare/nursing-home/2017/10/ |
| `cms_2018_10.zip` | https://data.nber.org/compare/nursing-home/2018/10/ |
| `cms_2019_11.zip` | https://data.nber.org/compare/nursing-home/2019/11/ |

Then run `uv run --extra train surveyrisk train` (about 30 seconds) and `uv run pytest`. Training also writes the test homes to `data/`, and three more tests then check the published results against them.

## Data

US Centers for Medicare and Medicaid Services, Nursing Home Compare, archived by NBER. See [DATA_LICENSES.md](DATA_LICENSES.md). Code: MIT.
