# JunctionSight AI evaluation report

Run **run-0561b5c26c1d** • completed

## Dataset and methodology

Dataset **junction-v1-2026-3**. The selected records span 3 synthetic scenes and 4 distinct visual tasks.

Each live prediction uses the rendered image and task instruction. A deterministic scene rule establishes the reference. Accuracy counts exact matches over all attempts, including transport failures. Offline rows come from a simulated baseline.

Dataset version **1.0**, seed **2026**. Stored attempts **8** of **8** planned.

## Models and results

| Model | Mode | Correct / attempted | Accuracy | Mean latency | Provider errors |
|---|---|---:|---:|---:|---:|
| gemini/gemini-3.1-flash-lite | live | 1 / 4 | 25.0% | 5909 ms | 0 |
| groq/qwen/qwen3.8-27b | live | 1 / 4 | 25.0% | 12392 ms | 0 |

Each model attempted the same task IDs in this run.

## Category findings

### gemini/gemini-3.1-flash-lite

| Category | Matches | Accuracy |
|---|---:|---:|
| counting | 0/1 | 0.0% |
| identification | 0/1 | 0.0% |
| lane\_occupancy | 0/1 | 0.0% |
| obstruction | 1/1 | 100.0% |

Highest observed category accuracy was 100.0% (obstruction).

Lowest observed category accuracy was 0.0% (counting, identification, lane\_occupancy).

### groq/qwen/qwen3.8-27b

| Category | Matches | Accuracy |
|---|---:|---:|
| counting | 0/1 | 0.0% |
| identification | 0/1 | 0.0% |
| lane\_occupancy | 0/1 | 0.0% |
| obstruction | 1/1 | 100.0% |

Highest observed category accuracy was 100.0% (obstruction).

Lowest observed category accuracy was 0.0% (counting, identification, lane\_occupancy).

## Example predictions

- **Match** · gemini/gemini-3.1-flash-lite · scene-2026:obstruction. North is the top of the image. An approach is named for the side it comes from. Which approaches have an orange-and-white barrier across at least one inbound lane? Inspect the entire intersection. Reply with a JSON array of unique approach names (north, east, south, west), or \[] for none. Reference: \[&quot;west&quot;]. Response: \`\`\`json \[&quot;west&quot;] \`\`\`.
- **Miss** · gemini/gemini-3.1-flash-lite · scene-2028:counting. North is the top of the image. An approach is named for the side it comes from. How many vehicles are in the inbound lane nearest the sidewalk on the south approach? Reply with one nonnegative JSON integer. Reference: 4. Response: \`\`\`json 2 \`\`\`.
- **Miss** · gemini/gemini-3.1-flash-lite · scene-2027:identification. North is the top of the image. An approach is named for the side it comes from. Use these vehicle classes: car (sedan), bus (long passenger vehicle), truck (box and cab), motorcycle (narrow body and rider), or emergency vehicle (roof lightbar). What type of vehicle is closest to the stop line in the inbound lane on the east approach? Reply with one JSON string chosen from &quot;car&quot;, &quot;bus&quot;, &quot;truck&quot;, &quot;motorcycle&quot;, &quot;emergency vehicle&quot;. Reference: motorcycle. Response: {&quot;motorcycle&quot;}.
- **Match** · groq/qwen/qwen3.8-27b · scene-2026:obstruction. North is the top of the image. An approach is named for the side it comes from. Which approaches have an orange-and-white barrier across at least one inbound lane? Inspect the entire intersection. Reply with a JSON array of unique approach names (north, east, south, west), or \[] for none. Reference: \[&quot;west&quot;]. Response: \`\`\`json \[&quot;west&quot;] \`\`\`.
- **Miss** · groq/qwen/qwen3.8-27b · scene-2028:counting. North is the top of the image. An approach is named for the side it comes from. How many vehicles are in the inbound lane nearest the sidewalk on the south approach? Reply with one nonnegative JSON integer. Reference: 4. Response: \`\`\`json 3 \`\`\`.
- **Miss** · groq/qwen/qwen3.8-27b · scene-2027:identification. North is the top of the image. An approach is named for the side it comes from. Use these vehicle classes: car (sedan), bus (long passenger vehicle), truck (box and cab), motorcycle (narrow body and rider), or emergency vehicle (roof lightbar). What type of vehicle is closest to the stop line in the inbound lane on the east approach? Reply with one JSON string chosen from &quot;car&quot;, &quot;bus&quot;, &quot;truck&quot;, &quot;motorcycle&quot;, &quot;emergency vehicle&quot;. Reference: motorcycle. Response: { &quot;vehicle\_type&quot;: &quot;car&quot; }.

## Limitations

Counts describe only the listed tasks. Several questions can use the same scene, so their outcomes are correlated. An error or an unparseable answer counts as a miss. Latency includes local request and proxy time. Token counts depend on provider reporting. Synthetic, top-down results do not certify a model for real traffic operations.
