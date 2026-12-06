# Evaluation methodology

The unit of evaluation is one model attempt on one task. Store the model identifier, task and scene IDs, instruction, reference, raw prediction, match flag, sanitized error, timestamp, elapsed wall time and reported tokens. A null token count means usage was unavailable. Reference answers come from the scene and task rules. The provider sees the PNG and public instruction. The private task record supplies the reference only after inference.

## Exact matching

The scorer expects a single JSON value. It also accepts a single fenced JSON block or an unquoted categorical label. Case and repeated whitespace are normalized in string values. Counts require an integer with zero tolerance. A boolean, quoted number or floating-point number fails an integer question. Multiple-choice questions use the option text. A list represents an unordered set with unique items. Objects must contain exactly the specified keys and satisfy the rule for every value. Extra prose, unexpected fields, duplicate keys and invalid structures cannot earn partial credit. Metrics give all tasks equal weight.

## Aggregation and comparisons

Accuracy is correct attempts divided by all attempted tasks. A provider failure and an incorrect response both count as misses. Error rate reports provider/transport failures separately, so a quota outage is visible. Latency is the mean elapsed milliseconds for timed attempts, including timed failures. Empty groups and ratios with a zero denominator are undefined and serialize as JSON null.

Per-category, difficulty, mode and model breakdowns use the same denominator. Categorical confusion matrices count reference rows against prediction columns, with dedicated columns for unavailable or malformed answers. For a set-valued task, each member is a binary retrieval target. Across that category, sum the sizes of intersection (true positives), prediction-only (false positives) and reference-only (false negatives). Micro precision is TP/(TP+FP), recall is TP/(TP+FN) and F1 is 2TP/(2TP+FP+FN). Invalid set responses and transport errors supply no retrieved members. Exact-match accuracy still penalizes an invalid answer to an empty-reference task. The benchmark does not request bounding boxes as predictions, so overlap metrics are inapplicable.

For a head-to-head result select one run, with at least two models in the same mode and the same unique attempted task IDs for every model. Rows from incomplete samples remain inspectable. Compare individual model results with their task counts. Category findings describe the observed sample. Reusing one image for several questions limits independence. A small sample, a changed provider model, nondeterministic output or a provider outage can affect conclusions.

## Offline mode and reports

Offline results come from a deliberately limited simulated baseline. They exercise the identical persistence, scoring, analysis and export paths. Only rows marked live are evidence about a real multimodal model. CSV exports individual attempts and protects spreadsheet formula fields. JSON preserves the run metadata, summaries and original records. Markdown reports include category findings and representative observed responses. This benchmark evaluates research tasks on synthetic scenes.
