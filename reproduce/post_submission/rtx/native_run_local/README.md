# RUN-LOCAL source overlay

This small overlay implements the RTX RUN-LOCAL lowering used by the saved latency panel. Its base is the public RefBound commit `de2192a57149150f4fea6811db2c3e8781563e2c`, specifically the [native RTX materializer](../../../../runtime/rtx/materialize_source.py), [profile](../../../../runtime/rtx/PROFILE.json), and existing native C4 worker. It retains the upstream MIT notice from [llama.cpp](../../../../runtime/rtx/LICENSE-LLAMA.txt); original experiment code follows the repository's MIT scope.

[BASELINE.json](BASELINE.json) pins the upstream llama.cpp revision `0fb8f157702702f33f4e018de8701b2569a1bc28`, the exact upstream tarball SHA-256 and size, the public native patch and worker identities, and this overlay's file hashes. Obtain that public tarball using the URL in BASELINE.json before materialization. Model weights and natural benchmark inputs are separate requirements and are not supplied here.

The overlay groups adjacent queries with equal physical extent along the sample dimension, preserving the one-column attention reductions. Outer Q8_0 projections remain grouped. The graph guard includes lowering identity, the complete ordered extent vector, and output-role/layout conditions. The transaction helper distinguishes ROW-CROP, RUN-LOCAL and WHOLE; its verifier-through-commit clock owns score rows and includes acceptance, trim, commit and final synchronization. It can write full numerical diagnostics to a caller-selected local directory; those generated payloads are outside this public data package.

For a fresh source directory, from the repository root:

```sh
python3 runtime/rtx/materialize_source.py --upstream-archive /path/to/pinned-upstream.tar.gz --out /path/to/rtx-run-local-input
```

After the materializer has validated the exact public bytes, normalize CRLF to LF in `source/src/llama-context.cpp`, `source/src/llama-graph.cpp` and `worker/worker.cpp`. Then, in that input directory:

```sh
git apply --check /path/to/RefBound/reproduce/post_submission/rtx/native_run_local/run_local.patch
git apply /path/to/RefBound/reproduce/post_submission/rtx/native_run_local/run_local.patch
```

Copy `transaction.inc` beside `worker/worker.cpp`. On Windows, [build_run_local.ps1](build_run_local.ps1) performs materialization, line-ending normalization, both patch steps, and the existing public native build, with all locations passed as parameters. For example:

```powershell
./reproduce/post_submission/rtx/native_run_local/build_run_local.ps1 `
  -Release C:/path/to/RefBound `
  -UpstreamArchive C:/path/to/pinned-upstream.tar.gz `
  -InputDirectory C:/path/to/fresh-input `
  -BuildDirectory C:/path/to/fresh-build `
  -Python python.exe -CMake cmake.exe -Ninja ninja.exe -Nvcc nvcc.exe
```

The materializer refuses an existing output directory. The recipe checks identities before normalizing line endings. The normalization was moved ahead of patch application because the byte-pinned public worker has CRLF endings while this overlay has LF.

**Validation in this delivery:** upstream hashes for the two affected backend files, their public native-patch output hashes, and the original public worker were checked; the three-file overlay passed `git apply --check` after LF normalization. This was a CPU source-applicability check. Full archive materialization, Windows CUDA build/link and new model/device qualification were not repeated here. A fresh binary has a new identity and must be qualified against independent q1 before being used to create new measurements. The historical anonymous timings retain their original identities; patch applicability is not a new performance run.
