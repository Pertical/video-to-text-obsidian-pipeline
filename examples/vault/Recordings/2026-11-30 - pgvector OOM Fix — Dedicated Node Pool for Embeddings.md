---
date: 2026-11-30
type: recording-session
source: "demo-call.mp4"
participants: [Priya Raghunathan, Tomasz (surname not mentioned)]
tags: [pgvector, kubernetes, oom, node-pools, helm]
---
# 2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings

## Summary
Priya Raghunathan and Tomasz reviewed the pgvector migration after the Kubernetes cluster was OOM-killed twice the previous week. Embedding workers share a node pool with the API, and index builds peak at 27.4 GiB of 32 GiB. They agreed to move embeddings to a dedicated node pool before Friday, Dec 4: Tomasz writes the Helm chart change by Thursday, and Priya updates the runbook.

## Key discussion points

### Why the cluster is running out of memory
- The cluster was OOM-killed twice last week, on Nov 24 and Nov 27 (slide). `[00:00:04]`
- Embedding workers share the node pool with the API. During a pgvector index build, peak memory reached 27.4 GiB of 32 GiB (slide). `[00:00:00]`

### Proposal: dedicated node pool
- Tomasz proposed moving the embeddings to a separate node pool before Friday. `[00:00:08]`
- The slide specifies 2 × r6i.2xlarge with taint `workload=embeddings:NoSchedule`, and moving pgvector index builds off the API nodes. `[00:00:15]`

## Decisions / working assumptions
- Embeddings move to a dedicated node pool, targeted before Fri Dec 4. Priya agreed to the proposal. `[00:00:54]`

## Action items
- [ ] Tomasz: Helm chart change for the embeddings node pool and tolerations, by Thu Dec 3 `[00:01:00]`
- [ ] Priya: update the runbook (slide: "OOM response for index builds") `[00:00:58]`

## Open questions
- Is 2 × r6i.2xlarge enough headroom for index builds? It was on the slide but not discussed.
- No one talked for about 40 seconds (0:15–0:55) while the proposal slide was up. Anything said off-mic then isn't captured.

## Visual notes

![[2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings/000000 pgvector migration status.jpg]]
Status slide: OOM dates, shared node pool, and peak memory during index builds. `[00:00:00]`

![[2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings/000015 Proposal dedicated node pool.jpg]]
The proposal: instance type, taint, and Friday target. `[00:00:15]`

![[2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings/000055 Next steps.jpg]]
Owners for the Helm chart and runbook. `[00:00:55]`

A terminal showing a `.env` file (API key and internal database URL) was on screen at 0:30–0:34. That frame was left out on purpose.

## Appendix
- Raw transcript: [[2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings/Raw Transcript]]
- Timestamped transcript: [[2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings/Timestamped Transcript]]
- Transcription metadata: [[2026-11-30 - pgvector OOM Fix — Dedicated Node Pool for Embeddings/Transcription Metadata]]
- Source recording: `demo-call.mp4` — not uploaded anywhere
- Note on duration: file and content are both 1:04; there was no silent tail
- Transcription model/settings: mlx-whisper, large-v3-turbo, Apple Silicon. No speaker diarization; turns are attributed from introductions and names used in conversation
- Timestamps: `[HH:MM:SS]` marks refer to the Timestamped Transcript and to the source recording
