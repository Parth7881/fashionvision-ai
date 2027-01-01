# Part 2 · Session 30 · Scheduled measurement evaluation

Owner requested a two-session finish. Session 30 covers local verification and the evidence audit. Session 31 is the planned decision point. The goal remains independent measurement and verified fit. A local test count cannot close those requirements.

## Evidence and selection

Reviewed G3 register, [measurement setup](../../measurement/README.md), [milestones](../MILESTONES.md), [tool choices](../TOOL_CHOICES.md) and [previous circumference trial](2026-12-18-350-fit-tolerance.md). No milestone change. Applied [Made With ML slices](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py) by site and lighting. [NIST bias](https://www.itl.nist.gov/div898/handbook/mpc/section4/mpc45.htm) supports separating calibration from actual operating conditions. [Bodygram inputs](https://docs.bodygram.com/platform/endpoints) include height in stats estimation. Such a result cannot serve as independent height truth. Public read access only. Drive metadata lookup found no matching project or chart filenames. No input data sent to providers. Register check verified 61 entries.

## Failure case and change

With one of two scheduled visits supplied, the individual reports each gave 100% of submitted records. The three-method matched subset could also show one entirely successful subject when the full local series had zero. Retain those descriptive metrics, but require a separate plan for the scheduled denominator.

[Paired scorer](../../measurement/paired_review.py) consumes held-out synthetic records in memory. It rejects extra, duplicate and misassigned records, preserves missing records and explicit refusals separately and reports completion across height and all planned sites. A numeric height counts as present even when wrong. Height error remains separate. Individual [girth rules](../../measurement/girth_study.py) share exact decimal boundary arithmetic. No averaging away failed visits. No equivalence between bust and underarm chest, or between girth and a garment label. No sizing authority. A caller could still submit a biased plan or mislabel inputs. No provenance claim.

The [eight tests](../../measurement/test_paired_review.py) initially failed at the missing module. All passed after implementation. Cross-checked all 4096 presence masks for four synthetic visits with one height and two site records per visit. An independent bit mask required all three records on each visit and both visits for a subject. Local complete, within-tolerance and subject counts agreed on all 4096 in 1.85 s. Photo method returned no results. Full measurement suite including optional SDK tests passed 396/396 in 51.890 seconds. Ruff clean. SDK tests use their configured public and synthetic inputs. No new phone or human trial, deployment or paid inference. GPT-6 local work.

## TUMHARA KAAM

No wall retake, human photo or purchase. See [chart review and remaining gates](2026-12-18-423-india-charts.md).
