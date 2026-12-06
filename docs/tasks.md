# Visual tasks and independent references

The pipeline takes an annotated synthetic intersection and its PNG. Sampling is deterministic from the integer seed and task-schema version. It emits at most one item per category per scene. Geographic directions refer to the frame. North is up. On a two-lane inbound approach the inner lane is nearest the yellow centerline. The outer lane is nearest the sidewalk. All visible vehicles are queued.

| Category | Image evidence and derivation | Answer |
| --- | --- | --- |
| Counting | Count all bodies within one specified inbound lane. | Integer |
| Identification | Inspect the vehicle nearest that lane's stop line. The instruction defines the five silhouette classes. | Choice |
| Queue comparison | Sum vehicles over all inbound lanes of two specified approaches, with an explicit tie outcome. | Choice |
| Spatial relation | Compare two uniquely typed vehicles within one lane by distance toward the center. | Choice |
| Lane occupancy | Report the count of bodies and presence of an orange-and-white barrier in one lane. | Typed JSON object |
| Obstruction | Inspect all approaches for barriers and collect the affected arms, including the empty-set case. | Unordered array |
| Signal state | Read the illuminated lens in the approach signal. | Choice |
| Orientation | Identify a class that occurs exactly once in the image, locate it and read its facing direction. | Choice |
| Route clearance | Count front vehicles that may advance in one simulation step. A lane contributes one exactly when occupied, unobstructed and green. Red and amber contribute zero. | Integer |

References derive exclusively from the scene graph and simulation rules. Each private package includes the expected typed answer, rule, source, format, scoring criteria, source seed, image SHA-256 and evidence object IDs with inclusive image-space bounding boxes. Lane boxes identify the full search region, including when the expected count is zero. A missing unique vehicle or pair suppresses that template. Ties and empty sets are legitimate answers. The two nominally similar count and occupancy questions require different outputs, and clearance requires combining the signal, lane membership and blockage.

## Validation boundary

Scene validation checks geometry, signal positions, lane containment, vehicle dimensions and non-overlapping stop-line order. Task generation decodes the actual PNG, checks the dimensions, requires a single opaque RGB frame without ancillary metadata and compares its pixels with a fresh deterministic render. Referenced objects must be in frame and show contrast. Revalidating a stored task regenerates its canonical package and compares every field and typed answer. Mutation tests cover erased pixels, hidden PNG text, empty queues, a transparent image, changed question wording, evidence coordinates and missing derivations.

These checks establish consistency within the synthetic rendering system. They share the renderer's conventions. Contrast and pixel agreement alone cannot prove that every human observer or model recognizes a small, stylized vehicle. The published sample can be inspected visually for such limitations. Models receive a plain image and the instruction; private packages and annotations are for operators and scoring.
