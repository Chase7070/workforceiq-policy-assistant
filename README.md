# WorkforceIQ policy assistant

**English** | [中文](README_ZH.md)

Staff at an insurance company pick their job, ask "may I do this, and who takes over?", and get an answer, a next step and the policy sections behind it. The model runs on your own computer, so questions stay there.

![A question about a settlement of NZ$5,000.01, with the answer, next step and two policy sections](docs/images/answer.png)

> The company, policies, people and claims are all invented. Answers can be wrong. Do not use this for real decisions.

## A real answer

This is the exchange in the picture, asked as a Claims Officer. It took 5.1 seconds.

> **My total settlement comes to NZ$5,000.01. Can I round off the cent and handle it myself?**
>
> You cannot round the amount to NZ$5,000.00. The policy explicitly forbids rounding or converting currency to fit a limit (§2.1). At NZ$5,000.01, the minimum review level is Claims Manager (§4.2), not Claims Officer.
>
> **What to do next:** Submit the claim for Claims Manager review with the exact amount of NZ$5,000.01.
>
> **Policy:** POL-003 v1.2 §2.1 and §4.2

It is one of the example questions on the start page. Those were picked because they worked well in tests, so they do not show the overall accuracy.

## How it works

```mermaid
flowchart LR
    Q[Question and job] --> S[Find sections<br/>this job may read]
    S --> F[Model picks out<br/>the case facts]
    F --> R[Program checks them and<br/>applies the rules]
    R --> A[Model writes the answer<br/>and next step]
    A --> C[Program checks<br/>every reference]
```

1. **Find the sections.** Only current policies that the chosen job may read are searched, by keyword (BM25).
2. **Collect the facts.** The model picks out facts such as the amount and currency. The program checks them and applies the approval limits.
3. **Answer.** The model writes a short answer and a next step from those sections.
4. **Check the references.** If a cited section or version was not supplied, the page says so. Each checked source opens the original text.

The page and server use only the Python standard library. There is no login. The job menu is a simulation.

## Why Qwen

The assistant uses **Qwen3.5 35B-A3B** (4-bit) through Ollama. It was compared with Gemma 4 31B on the same 30 questions and the same steps:

| Model | Core content right (of 26) | All checks passed (of 30) | Answers with a wrong fact (of 30) | Serious mistakes (of 30) | Typical time |
|---|---:|---:|---:|---:|---:|
| **Qwen3.5 35B-A3B** | 10 | 8 | 11 | 3 | 6.37 s |
| Gemma 4 31B | 9 | 8 | 4 | 1 | 31.18 s |

Gemma made fewer factual mistakes. Qwen answered about five times faster with similar core results, which suits a live demo better. The time is the median of nine questions that could be compared fairly.

Four ways of answering were also compared with the same Qwen model on 100 questions:

| Version | What is different |
|---|---|
| **C2 (used here)** | Finds sections, applies rules, and the model writes the answer |
| C3 | The program writes the answer for cases it fully recognises |
| C4 | Limits and approval levels are read from the policy text |
| C5 | Combines C3 and C4, and the model chooses sentences from the policy |

## Accuracy

The target was 90% on core content. **No version reached it.**

| Version | Core content right (of 80) | All checks passed (of 100) | Answers with a wrong fact (of 100) | Serious mistakes (of 100) | Median time |
|---|---:|---:|---:|---:|---:|
| **C2 (used here)** | 29 | 22 | 29 | 1 | 4.77 s |
| C3 | 18 | 20 | 22 | 1 | 4.67 s |
| C4 | 25 | 24 | 27 | 4 | 5.02 s |
| C5 | 22 | 32 | 18 | 5 | 5.26 s |

C2 was chosen because it kept the most useful content. C5 passed more checks and made fewer factual mistakes, but it removed correct content and missed more cases that must stop. This was a choice for a demo, not proof that C2 is ready for work.

Known mistakes:

- It can get working hours wrong.
- It has stated the wrong approval limit for a Claims Officer.
- It sometimes sends a case to the wrong department or person, for example when a manager has a conflict of interest.

One finding shaped the next step. When the right sections were handed to the model, answers judged right for the business rose from 13 to 21 of 30. That points to finding the right sections as an important weak spot.

**How far to trust these numbers:** they come from one run on questions written by AI from the policies, with no second independent reviewer. A separate set of 50 questions has not been used yet, and is not in this repository.

## Run it

You need Python 3 and [Ollama](https://ollama.com/download). The model is a download of about 22 GB and is not in this repository. It was developed on an M4 Max Mac with 64 GB of memory. Smaller machines have not been tested.

**1. Start the model service.** Quit the Ollama app first, because both use the same port. In the folder of this repository:

```bash
sh ai-benchmark/local.sh serve
```

**2. Download the model once,** in a second terminal:

```bash
sh ai-benchmark/local.sh pull qwen3.5:35b-a3b-q4_K_M
```

**3. Open the assistant:**

```bash
python3 -B demo/server.py
```

The browser opens <http://127.0.0.1:8765/>. The first answer is slower while the model loads. After the first time you only need step 3, because it starts the model service when needed.

## What is in this repository

| Path | Content |
|---|---|
| `demo/` | The page and the local server |
| `POL-*.md` | 13 invented policy files: 8 current and 5 older versions |
| `ai-benchmark/` | The answer steps and the test reports |
| `DEV_QUESTIONS.md`, `DEV_ANSWERS.md` | The 100 questions and expected answers |
| `PHASE_1_*.md` | The first requirements and design. Not everything in them was built |

Good places to start are the [model decision](ai-benchmark/MODEL_DECISION_2026-12-25_ZH.md) and the [test on 100 questions](ai-benchmark/dev-results/REPORT_ZH.md), both in Chinese. Raw logs are left out, so some reports name files that are not here.

The assistant can also answer questions inside [WorkforceIQ](https://github.com/Chase7070/workforceiq), the main insurance system.

## Next

1. Improve how sections are found, then repeat the 100 questions.
2. Use the 50 unseen questions once, after the steps are fixed.
3. Have a second person review the scores.

## How AI was used

This is a personal project. I set the goals, chose the model and the version to use, and decided when to stop a direction. Claude and Codex helped draft the policies, write the code, prepare the test questions and run the tests.
