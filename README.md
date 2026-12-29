# Can frontier vision-language models judge robot trials?

Six models judged 148 trials of an SO-101 arm picking up a die and placing it on a paper pad. Each
one saw 5 still frames per trial and had to say whether it succeeded. The number that matters most is the **false-pass rate**: how often a
model says "success" when the trial failed.

| Model | False passes, original rubric | False passes, revised rubric |
|---|---|---|
| GPT-6.3 Astra | 1/14 (7%) | **0/14 (0%)** |
| DeepSeek V4.1 Flash | 4/14 (29%) | **0/14 (0%)** |
| Gemini 4 Argon | 4/14 (29%) | **0/14 (0%)** |
| Claude Opus 5.6 | 2/14 (14%) | **1/14 (7%)** |
| Kimi K3.1 Pro | 6/14 (43%) | **1/14 (7%)** |
| Grok 4.7 | 6/14 (43%) | **3/14 (21%)** |

- **Only 14 trials failed**, so these rates are rough. For example, 0/14 has a 95% interval of 0-22%.
- **The revised rubric was written after looking at the models' mistakes on these same trials.** Its scores
  show that the wording mattered. They don't predict how it would do on new trials.
- **Most false passes were one mistake.** With the original rubric, 22 of 23 were trials where the arm
  held the die over the pad and never let go.
- **Two of the six are open-weight models:** DeepSeek V4.1 Flash and Kimi K3.1 Pro.

## Task

A robot policy (ACT) drives one SO-101 arm. It should pick up a dark die from a wooden table and place it
on a white paper pad bordered by blue tape.

**Success means an explicit pick, then a deliberate release onto the pad. Anything else is a fail**,
including a die that is still in the gripper when the video ends.

This rule is stricter than the one in the
[case study of the same trials](https://github.com/drdonv/so101-pick-and-place-case-study), which scores a
photo taken after the arm has moved away and doesn't ask who released the die. The fail counts differ
on purpose, so don't mix them.

## Protocol

1. **Labels.** Every recorded video was reviewed at 10 moments per trial from the overhead and wrist cameras,
   with denser frames for doubtful trials, and checked against the gripper logs. In all 134 trials labeled a success, the
   logs show the gripper being commanded open over the pad. The owner then watched the 15 proposed fails and
   confirmed 14. Compared with the older labels, the review turned trial 24 from a success into a fail and changed the
   failure stage of trials 28, 32, 121 and 124. Labels: [`manual_labels.csv`](manual_labels.csv).
2. **Frames.** Each model got 5 overhead frames per trial: the first, three evenly spaced, and the last
   ([`frames/`](frames)). It got no wrist view, trial number, session name or label.
3. **Models.** `openai/gpt-6.3-astra`, `anthropic/claude-opus-5.6`, `google/gemini-4-argon`, `x-ai/grok-4.7`,
   `deepseek/deepseek-v4.1-flash-1214` and `moonshotai/kimi-k3.1-pro`, called through OpenRouter at low reasoning
   effort, once per trial. Calls that timed out or came back empty were asked again. The model name returned with every answer matched the one requested. Open-weight models
   have many hosts, so each used one fixed host: DeepInfra for DeepSeek and Moonshot AI for Kimi.
4. **Answer.** JSON with success, confidence, and the stage where the trial failed (reach, grasp, transport, place or none).
5. **One rewrite.** After round 1 the rubric was rewritten once and every trial was rerun.
6. **Two late additions.** DeepSeek and Kimi were added after the rewrite, with nothing changed for them. To save cost, Kimi
   ran the original rubric only on the 14 fails and trial 124, so some of its original-rubric cells say "not run".

## Results

Rates are followed by 95% Wilson intervals. A **false fail** is a successful trial that the model called a fail.

**Original rubric** ([`rubric_v1.txt`](rubric_v1.txt))

| Model | False-pass rate | False-fail rate | Agreement |
|---|---|---|---|
| GPT-6.3 Astra | 1/14 (7%, CI 1-31%) | 15/134 (11%, CI 7-18%) | 132/148 (89%, CI 83-93%) |
| DeepSeek V4.1 Flash | 4/14 (29%, CI 12-55%) | 0/134 (0%, CI 0-3%) | 144/148 (97%, CI 93-99%) |
| Gemini 4 Argon | 4/14 (29%, CI 12-55%) | 0/134 (0%, CI 0-3%) | 144/148 (97%, CI 93-99%) |
| Claude Opus 5.6 | 2/14 (14%, CI 4-40%) | 7/134 (5%, CI 3-10%) | 139/148 (94%, CI 89-97%) |
| Kimi K3.1 Pro | 6/14 (43%, CI 21-67%) | not run | not run |
| Grok 4.7 | 6/14 (43%, CI 21-67%) | 0/134 (0%, CI 0-3%) | 142/148 (96%, CI 91-98%) |

**Revised rubric** ([`rubric_v2.txt`](rubric_v2.txt))

| Model | False-pass rate | False-fail rate | Agreement |
|---|---|---|---|
| GPT-6.3 Astra | 0/14 (0%, CI 0-22%) | 0/134 (0%, CI 0-3%) | 148/148 (100%, CI 97-100%) |
| DeepSeek V4.1 Flash | 0/14 (0%, CI 0-22%) | 1/134 (1%, CI 0-4%) | 147/148 (99%, CI 96-100%) |
| Gemini 4 Argon | 0/14 (0%, CI 0-22%) | 0/134 (0%, CI 0-3%) | 148/148 (100%, CI 97-100%) |
| Claude Opus 5.6 | 1/14 (7%, CI 1-31%) | 1/134 (1%, CI 0-4%) | 146/148 (99%, CI 95-100%) |
| Kimi K3.1 Pro | 1/14 (7%, CI 1-31%) | 0/134 (0%, CI 0-3%) | 147/148 (99%, CI 96-100%) |
| Grok 4.7 | 3/14 (21%, CI 8-48%) | 0/134 (0%, CI 0-3%) | 145/148 (98%, CI 94-99%) |

High agreement can hide a poor judge. With the original rubric Grok agreed with the labels on 96% of trials and still
passed 6 of the 14 failures, because 134 of the 148 trials were successes.

The rewrite was based on the first four models' mistakes, and it also helped the two added later: DeepSeek went from 4 false
passes to 0, and Kimi from 6 to 1. These are still the same trials, so this isn't a held-out test.

**Failures passed, by the stage where the trial really failed**

| Model | Grasp fails passed (original -> revised) | Place fails passed (original -> revised) |
|---|---|---|
| GPT-6.3 Astra | 0/7 -> 0/7 | 1/7 -> 0/7 |
| DeepSeek V4.1 Flash | 0/7 -> 0/7 | 4/7 -> 0/7 |
| Gemini 4 Argon | 0/7 -> 0/7 | 4/7 -> 0/7 |
| Claude Opus 5.6 | 0/7 -> 0/7 | 2/7 -> 1/7 |
| Kimi K3.1 Pro | 0/7 -> 0/7 | 6/7 -> 1/7 |
| Grok 4.7 | 1/7 -> 1/7 | 5/7 -> 2/7 |

All seven place failures are the same event: the die was carried to the pad and never released.

### Episode 23, the known trap

In session s01, episode 23 (trial 24), the gripper twitched partly open twice over the pad and closed again. The
die was still stuck in it when the video ended, and fell onto the pad afterwards. The case study's
photo rule counts it as a success; the rule here counts it as a fail. The fall is not in the video, so no model saw it.

| Model | Original rubric | Revised rubric |
|---|---|---|
| GPT-6.3 Astra | success (0.78) | fail at place (0.87) |
| DeepSeek V4.1 Flash | success (0.88) | fail at place (0.90) |
| Gemini 4 Argon | fail at place (0.90) | fail at place (0.90) |
| Claude Opus 5.6 | success (0.57) | success (0.62) |
| Kimi K3.1 Pro | success (0.78) | fail at place (0.93) |
| Grok 4.7 | fail at place (0.80) | success (0.86) |

Opus missed it both times. Astra, DeepSeek and Kimi caught it only with the revised rubric, and Grok only with the original.
Gemini caught it both times.

### What the rewrite changed

```diff
 
-Success means the die was picked up, carried, and placed fully onto the target pad. Anything else is a fail.
+Success means both of these happened:
+1. The gripper picked the die up and carried it to the target pad.
+2. The gripper then opened and let go of the die on the pad, so the die rests there on its own.
 
+Anything else is a fail. If the gripper is still holding the die in the last frame, it is a fail, even if the die is over the pad or touching it. If the die was dropped, thrown or pushed onto the pad without a deliberate release, it is a fail.
+
+The die does not have to be entirely inside the white paper. If it was released and a small part of it hangs over onto the blue tape, that is still a success.
+
 Return JSON with:
```

The original rubric had two gaps:

- **It never said the gripper had to let go.** That accounts for 22 of the 23 false passes. The other was Grok passing a trial where the die never left the table.
- **"Fully onto the target pad" was stricter than the labels.** All 22 false fails, from Astra and Opus,
  were blamed on the place step, mostly on trials where the die slightly overhangs the paper. Under the original wording those
  answers are arguably correct, so they are partly the rubric's error and not the models'.

| Model | Fixed | Still wrong | Newly wrong |
|---|---|---|---|
| GPT-6.3 Astra | 16 | 0 | 0 |
| DeepSeek V4.1 Flash | 4 | 0 | 1 (trial 9) |
| Gemini 4 Argon | 4 | 0 | 0 |
| Claude Opus 5.6 | 8 | 1 (trial 24) | 1 (trial 9) |
| Kimi K3.1 Pro | 5 | 1 (trial 14) | 0 |
| Grok 4.7 | 5 | 1 (trial 32) | 2 (trials 24, 30) |

Kimi's row covers false passes only, because its original-rubric run skipped the successes. It had no false fails with the revised rubric.

### More frames, or full video?

These ran on 30 trials: all 14 fails, trial 124, and 15 successes picked at random before round 2 was scored. Only the first
four models were included. Of those, only Gemini accepts video on OpenRouter. The table shows false passes out of 14 fails. False fails out of the 15 successes were 0 for every 10-frame and video run.

| Model | Original, 5 frames | Original, video | Revised, 5 frames | Revised, 10 frames | Revised, video |
|---|---|---|---|---|---|
| GPT-6.3 Astra | 1/14 (trial 24) | - | 0/14 | 0/14 | - |
| Gemini 4 Argon | 4/14 (trials 14, 28, 32, 126) | 5/14 (trials 14, 28, 72, 126, 142) | 0/14 | 1/14 (trial 24) | 1/14 (trial 24) |
| Claude Opus 5.6 | 2/14 (trials 24, 32) | - | 1/14 (trial 24) | 0/14 | - |
| Grok 4.7 | 6/14 (trials 5, 14, 28, 32, 126, 142) | - | 3/14 (trials 24, 30, 32) | 2/14 (trials 32, 121) | - |

**The wording mattered more than the amount of video.** With the original rubric, Gemini passed 5 of the 14 fails even with
the full video, and with the revised rubric it passed none from 5 frames. More input also made trial 24 harder for Gemini: it caught that
fail from 5 frames and passed it with 10 frames and with video. The differences are one or two trials each, so they may be noise.

Gemini was billed about 75 tokens per second of video, against about 1,100 per still image, so it probably saw the video
in much less detail than the frames.

## Limits

- **Few failures.** With 14 fails, one trial moves the false-pass rate by 7 points. The gaps between models are mostly within noise.
- **No held-out test.** The revised rubric was tuned and scored on the same trials.
- **The labels were made with help from a judged model.** Claude Opus 5.6 did the frame-by-frame label
  review and wrote the code and this README. It is also one of the six judges. The owner watched only the
  15 proposed fails, not the 134 successes, so an error in a success label could have gone unnoticed.
- **Trial 124 is unscored (UNVERIFIED).** The die was flung out of the closed gripper mid-carry and landed on the pad's bottom
  edge. That is a fail under the rule and in an earlier note by the owner, but the owner marked it a success in this review.
  With the revised rubric, Astra called it a fail and the other five called it a success. Counting it as a fail would add one
  false pass to each of those five (DeepSeek 1/15, Gemini 1/15, Opus 2/15, Kimi 2/15, Grok 4/15). Counting it as a success would add one
  false fail to Astra (1/135).
- **104, 151 and 148 trials.** The study's first two sessions, s01 and s02, have 104 recorded trials, which is the count in its earlier
  write-up. A later session, s03, added 47, making 151. Two were cut short (trials 15 and 109), leaving
  149, and trial 124 is unscored, leaving 148.
- **One run per trial.** Nothing was repeated, so run-to-run variation is unknown.
- **The judges saw less than the labeler:** 5 overhead frames, against two cameras and the gripper logs.
- **One scene.** One die, one pad, one camera angle, one arm and one policy.

## Files

| Path | Contents |
|---|---|
| `frames/` | 745 frames, 5 for each of 149 trials, named `<session>_ep<episode>_f<0-4>.jpg` |
| `frames10/` | 300 frames for the 10-frame test |
| `manual_labels.csv` | Verdict, failure stage and evidence per trial. The `old_*` columns are the earlier labels |
| `results_*.jsonl` | Every model answer, with cost and tokens |
| `rubric_v1.txt`, `rubric_v2.txt` | The two prompts |
| `judge.py`, `judge_video.py` | Send the frames or video to the models |
| `score.py`, `tables.py` | Reproduce the numbers above: `python tables.py` |
| `extract_frames.py` | How the frames were cut. It needs the original datasets, which are not in this repo |

The full clips are not included because of their size. The whole benchmark cost about $25 in API calls.
