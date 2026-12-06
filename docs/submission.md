# Official submission deck content

The headings follow the eleven slides of the supplied idea deck. Insert screenshots and metrics from the exported run chosen for presentation. Use the track title from the Participant Guide.

| Slide | On the slide | Visual or presenter cue |
| --- | --- | --- |
| 1 · Team and problem | **JunctionSight AI** · Neural Nova · Innodata AI Hackathon · Track 2, Visual Problem & Model Evaluation. Which intersection details can a multimodal model read reliably? | Use a generated scene as the opening visual. Fill the team-leader field with the registered name. |
| 2 · Brief about the idea | A seeded traffic-scene generator produces images, visual questions and independent reference answers. The evaluator measures model responses against those references. | Show the same scene as an image, a question and a reference in three successive reveals. |
| 3 · Opportunity and USP | Researchers need reproducible examples of counting, spatial interpretation and rule-following before selecting a model for traffic analysis. A lane read incorrectly can change a queue estimate. | Show two approaches in one scene and explain why reading the wrong one changes the answer. |
| 4 · Features | Vary geometry, queues, vehicle types, signals and obstructions. Generate multiple task formats. Validate evidence, score responses and retain failures. | Use three actual prompts from different categories. Display ground truth separately. |
| 5 · Process | Seed → scene JSON and PNG → question and evidence → validation → image inference → scoring → report. | Highlight the adapter input, which contains just the prompt and PNG. |
| 6 · Working interface | Generate a dataset, explore its accepted tasks, select a model and inspect a run. | Insert screenshots of the current dashboard and task explorer. |
| 7 · Architecture | React UI, FastAPI service, deterministic Python generator, Pillow renderer, validator, provider adapters and SQLite storage. | Use the data-flow diagram in the architecture note. Trace the reference and prediction to the scorer. |
| 8 · Technologies and tools | Python, Pillow, FastAPI, SQLite, React, TypeScript, Vite, pytest, curl, Docker and Codex. Gemini and Groq integrations are subject to the configured account's capabilities. | Identify only models with actual image-inference rows in the selected report. |
| 9 · Cost | Scene generation, validation and offline evaluation run locally. Live evaluation adds provider calls proportional to the number of tasks × models, plus discovery probes. | Show recorded token usage where supplied. Verify pricing and limits with the actual provider account before quoting a cost. |
| 10 · Evidence and findings | Report run ID, task and scene counts, exact model IDs, category scores and errors. Show an exact-match success and a failure or explicitly state if the sample contains none. | Open the exported report to the relevant rows. Label offline runs, report uncertainty and avoid ranking models evaluated on different samples. |
| 11 · Close | Neural Nova delivers the runnable pipeline, task packages, evidence, technical explanation and walkthrough materials. The next research question is whether the same failure patterns persist under a different visual style. | End with one observed failure or coverage gap and a reproducible seed. |
