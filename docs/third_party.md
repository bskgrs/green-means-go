# Third-party boundaries and provenance

## Open Pit Wall

Inspected source: the owner's existing local Open Pit Wall checkout, with upstream
package metadata pointing to https://github.com/IAmTomShaw/open-pit-wall.
The inspected upstream license is MIT, copyright (c) 2026 Tom Shaw.

The repository was used to establish replay payload semantics and preserve the
owner's existing telemetry experiment. No replay server, loader, or upstream
engine code was copied into `src/green_means_go`. It is not a runtime dependency
of the completed-lap package. Its original checkout and Git changes are untouched.

The local `test_telemetry.py` experiment and associated outputs were copied
byte-for-byte into `proof_of_concept/telemetry`. The upstream LICENSE is included
there as provenance; this does not assert that all local experimental additions
were authored by upstream or assign a new license to the owner's work.

## FastF1

FastF1 3.8.3 is a declared dependency; installed source was inspected to determine
lap and context semantics. The adapter uses public Session properties. Source
timing values and source flags are retained; derived fields are distinguished.
FastF1's processed data may contain upstream corrections/defaults.

No FastF1 library source is vendored. Installation retains the dependency's own
license metadata. Data redistribution rights are not inferred from software
licenses. This project has not published or redistributed a new race dataset.

## Green Means Go

The completed-lap module and tests originate in the prior Task 2 delivery.
Their originals are archived before integration. No new license has been chosen
for the owner's project. The preservation manifest records source paths and
SHA-256 equality for all archived and proof-of-concept files.
