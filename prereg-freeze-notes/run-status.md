# Stage 2 measured run

Wave 1 paused before slot 7. Fourteen assignments finished across six sealed blocks. All six block facts were posted in Foundry, read back and imported. No slot 7 arm started. The persistent prereg-freeze bundle and results/stage2-measured directory were used.

Two frozen launches paused at preflight with CalledProcessError. A read-only diagnostic reproduced exit 1, with empty stderr and 36/37 checks passed. Nudge returned 5,000 distinct IDs on each surface with matching ID sets. The failed check was the thirdparty-codemode tool schema pin. Expected SHA-256 1681c5f0e35dc3baae74f013fff19f31144809a0212863979a5ac811a5941643, observed 596c208c8fbc33400a33d7a9264a013219ef331ed6f58fbf24613d8c943f6646. No runner active. Frozen files and fixtures were left untouched.
