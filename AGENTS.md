# JunctionSight contributor instructions

Start in docs/AI_HANDOFF.md. Use the existing checkout, inspect git status and preserve local edits. Keep the traffic-scene benchmark within Innodata Track 2. Treat this as a single-operator synthetic research tool.

Use the server-side adapters for all model requests. Send only the instruction and PNG. Groq HTTP secrets require the configured HTTPS proxy, matching destination and placeholder. Preserve stdin handling and hostname restrictions. Keep credentials out of logs, exports, tests, screenshots and git. Obtain operator approval before changing bindings.

Keep scene and task generation deterministic within each version. Changing visual semantics requires a versioned sample and reference revalidation. Run the offline suite after changes. Keep simulated output labelled offline, provider failures visible, and compare matched task IDs only. Refresh checkpoints, stage intended files, scan the index and push tested milestones using a normal fast-forward push.
