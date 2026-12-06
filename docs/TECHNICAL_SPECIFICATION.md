# Track 2 technical specification

The Participant Guide requires a practical visual problem on a selected image family, the pipeline, task outputs and findings on model strengths and weaknesses. Its five shared deliverables are runnable code, sample outputs, validation evidence, a technical explanation and a walkthrough video. The idea deck proposes automated generation with independent verification and a dashboard. This implementation applies its visual portion to traffic monitoring research.

Use [scene rules](tasks.md), [evaluation methodology](methodology.md), [architecture](../ARCHITECTURE.md) and the [API contract](API_DOCUMENTATION.md) as the technical specification. Three- and four-arm intersections vary queues, lane count, vehicle class, heading, signals and obstruction. Stop-line order and the stated movement rule define references. All generation is deterministic. A validator checks the rendered frame and evidence. A blind baseline is the offline control. Successful real image probes gate live models.

Acceptance requires generating at least 30 varied scene/task pairs, validating evidence, executing a matched model sample when accessible, exporting findings, and running automated tests and the walkthrough. Report the number of errors and examples alongside accuracy. These schematic images do not validate operation on camera footage.
