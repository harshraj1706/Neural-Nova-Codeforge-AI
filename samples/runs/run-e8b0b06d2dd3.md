# JunctionSight AI evaluation report

Run **run-e8b0b06d2dd3** • completed

## Dataset and methodology

Dataset **junction-v1-1706-30**. The selected records span 12 synthetic scenes and 18 distinct visual tasks.

Each live prediction uses the rendered image and task instruction. A deterministic scene rule establishes the reference. Accuracy counts exact matches over all attempts, including transport failures. Offline rows come from a simulated baseline.

Dataset version **1.0**, seed **1706**. Stored attempts **18** of **18** planned.

## Models and results

| Model | Mode | Correct / attempted | Accuracy | Mean latency | Provider errors |
|---|---|---:|---:|---:|---:|
| offline/baseline | offline | 2 / 18 | 11.1% | 0 ms | 0 |

At least two models are required.

## Category findings

### offline/baseline

| Category | Matches | Accuracy |
|---|---:|---:|
| counting | 0/2 | 0.0% |
| identification | 0/2 | 0.0% |
| lane\_occupancy | 0/2 | 0.0% |
| obstruction | 0/2 | 0.0% |
| orientation | 0/2 | 0.0% |
| queue\_comparison | 0/2 | 0.0% |
| route\_clearance | 2/2 | 100.0% |
| signal\_state | 0/2 | 0.0% |
| spatial\_relation | 0/2 | 0.0% |

Highest observed category accuracy was 100.0% (route\_clearance).

Lowest observed category accuracy was 0.0% (counting, identification, lane\_occupancy, obstruction, orientation, queue\_comparison, signal\_state, spatial\_relation).

## Example predictions

- **Match** · offline/baseline · scene-1716:route\_clearance. North is the top of the image. An approach is named for the side it comes from. On the south approach, how many vehicles may enter in the next simulation step? In this benchmark exactly one front vehicle per occupied lane may enter if its signal is green and its lane has no orange-and-white barrier. Red and amber hold all vehicles. Ignore other approaches. Reply with one nonnegative JSON integer. Reference: 0. Response: 0.
- **Match** · offline/baseline · scene-1723:route\_clearance. North is the top of the image. An approach is named for the side it comes from. On the south approach, how many vehicles may enter in the next simulation step? In this benchmark exactly one front vehicle per occupied lane may enter if its signal is green and its lane has no orange-and-white barrier. Red and amber hold all vehicles. Ignore other approaches. Reply with one nonnegative JSON integer. Reference: 0. Response: 0.
- **Miss** · offline/baseline · scene-1730:counting. North is the top of the image. An approach is named for the side it comes from. How many vehicles are in the inbound lane on the east approach? Reply with one nonnegative JSON integer. Reference: 1. Response: 0.
- **Miss** · offline/baseline · scene-1734:identification. North is the top of the image. An approach is named for the side it comes from. Use these vehicle classes: car (sedan), bus (long passenger vehicle), truck (box and cab), motorcycle (narrow body and rider), or emergency vehicle (roof lightbar). What type of vehicle is closest to the stop line in the inbound lane on the north approach? Reply with one JSON string chosen from &quot;car&quot;, &quot;bus&quot;, &quot;truck&quot;, &quot;motorcycle&quot;, &quot;emergency vehicle&quot;. Reference: motorcycle. Response: 0.

## Limitations

Counts describe only the listed tasks. Several questions can use the same scene, so their outcomes are correlated. An error or an unparseable answer counts as a miss. Latency includes local request and proxy time. Token counts depend on provider reporting. Synthetic, top-down results do not certify a model for real traffic operations.
