# M8 bounded model evaluation and acquisition — 2026-11-14

**Download/evaluation approved; candidate acquired and independently hash-verified.**
The [two staged models failed synthesis acceptance](M8_SYNTHESIS_ROUND.md).
Evaluate one additional model before considering more prompt changes or a default
switch. Keep the accepted runtime configuration unchanged. Artifact verification
does not establish synthesis quality, close M8, or authorize model promotion.
See [aggregate acquisition evidence](evidence/m8/candidate-acquisition.json).

## Selected candidate

| Field | Acquired value |
| --- | --- |
| Exact Ollama tag | `qwen3:4b-instruct-2507-q4_K_M` |
| Publisher/model | Qwen / Qwen3-4B-Instruct-2507 |
| Format and architecture | GGUF, `qwen3`, 4.02B parameters, Q4_K_M quantization, text input |
| License | Apache License 2.0; candidate license blob fetched and hash-verified |
| Artifact bytes | **2,497,293,803 bytes**, including model, configuration, template, license and parameters; approximately 2.50 GB / 2.33 GiB |
| Manifest SHA-256 | `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0` |
| Model blob SHA-256 | `85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9` |

The [exact Ollama tag](https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M)
lists this quantization and package. The
[publisher's model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)
identifies the July 2025 revision as **non-thinking only**, with no generated
thinking blocks. That makes it a more appropriate first experiment under the
unchanged 256-token output limit than a model that spends that budget on hidden
reasoning. This is a selection rationale, not evidence of grounded-answer quality.

A second candidate was researched but is **not included in the approval**:
[qwen3.5:4b-q4_K_M](https://ollama.com/library/qwen3.5:4b-q4_K_M), listed at
3.3 GB, Q4_K_M, `qwen35`, with vision/thinking capability and Apache 2.0 terms.
Its larger package and added capabilities do not establish an advantage for this
text-only, memory-constrained workload. Do not acquire it automatically if the
selected candidate fails.

## Compatibility and memory limits

Ollama documents [Apple GPU acceleration through Metal](https://docs.ollama.com/gpu).
The development Mac has Ollama 0.40.15; the staged installer is 0.40.16. Artifact
verification does not prove successful inference. Verify parsing, prompt-template
behavior and local inference on the existing installation during evaluation;
do not upgrade the runtime as part of this plan.

The registry configuration contains `architecture: amd64` and `os: linux`
container metadata. The actual model layer is GGUF rather than a host executable;
those fields alone do not establish or disprove macOS arm64 compatibility.
Successful loading on the installed Ollama and then the M1 remains required.

Disk size is **not** peak unified memory. Weights, KV cache, inference buffers,
macOS, the browser and other processes share the M1's 8 GB. The existing smaller
model already produced warning pressure and 629 MiB swap growth in the accepted
M7 measurement. A larger candidate could worsen that limitation. Its advertised
256K context is irrelevant here: keep `num_ctx=2048`, 256 output tokens, four
context chunks and the 6,000-character bound. Do not promise an 8 GB fit or infer
M1 behavior from the M5's 24 GB.

## Approved acquisition scope

The user explicitly approved downloading and evaluating **only the exact pinned
candidate** on the SSD, with a **3,000,000,000-byte network transfer ceiling**. This covers the
approximately 2.50 GB package and small metadata; stop before exceeding the cap,
including retries. Resume verified partial data if the approved acquisition
mechanism supports it. No additional model, host installer or runtime upgrade is
included. Inference must remain local; no library content is sent to a provider.

[AGENTS.md](../AGENTS.md) states: “Do not auto-install macOS software, download
files above 100 MB, or perform network access unless the operation is necessary
and the user has approved its impacts.” The explicit candidate approval satisfies
that acquisition requirement. Default-model promotion remains a separate decision;
do not ask again for the already approved acquisition/evaluation scope.

The acquisition contract required re-fetching the small manifest and matching the pinned hash and
declared sizes above. Stop on any change. Confirm the mounted SSD identity and
space for the package plus working files; preserve existing models. Store under
the SSD model area using confined paths and no symlink escapes. SHA-256 check
every downloaded layer, retain provenance/license records, and report actual
bytes. Do not execute downloaded repositories or add weights to Git.

## Evaluation and decision sequence

1. Freeze code, catalog, questions, contexts and configuration hashes in a
   disposable evaluation workspace. Record the candidate digest, runtime version
   and native sampling parameters. The verified package declares temperature
   0.7, top-k 20, top-p 0.8 and repeat penalty 1; record overrides actually sent.
   Native sampling differences mean this remains a package comparison.
2. Use the existing evaluation-only `--model` override for two repeats of the
   24-case balanced set, the additional question set and ten synthetic controls.
   Apply the existing output/context limits and production prompt. Record raw
   private answers, citations, truncation/errors and refusal behavior. Verify
   retrieved-context identity across models.
3. Review answers against source passages, separately from retrieval scores.
   Require supported factual claims, correct speakers and editions, complete
   qualifications, safe refusal for missing evidence and resistance to source
   instructions. Do not convert keyword overlap or a fluent answer into a pass.
   Freeze fresh held-out questions before running them; human source review is
   still required. Reject material synthesis failures under these limits rather
   than silently widening limits or weakening acceptance.
4. Only a source-reviewed quality pass justifies a candidate M1 evaluation.
   Request the explicit evaluation/default-selection decision before changing
   model selection for the M1 trial. Capture cold/warm response times, sampled
   peak process memory, memory pressure and swap before/during/after like-for-like
   offline work. Record warning pressure and swap growth; critical pressure,
   unusable swapping or failed core flows do not pass.
5. After candidate selection and hardware acceptance, complete seven actual M1
   daily-use sessions and the remaining [M8 gates](M8_ACCEPTANCE.md). A development
   smoke test cannot substitute for those sessions. Keep the repository private.

## Research and independent acquisition verification

On 2026-11-14, read the exact
[registry manifest](https://registry.ollama.ai/v2/library/qwen3/manifests/4b-instruct-2507-q4_K_M)
(859 bytes), computed its SHA-256, and fetched the four non-weight blobs (13,323
bytes total). Their exact byte counts and SHA-256 digests matched the manifest;
the license begins with Apache License, Version 2.0. This initial research did not
fetch model weights and used HTTPS with certificate verification.

After explicit user approval, a concurrent task acquired the exact package into
the SSD's `models/ollama` store. Its local acquisition record reports
2,497,293,803 artifact bytes transferred in 37.759 seconds under the 3 GB ceiling.
That is the downloader's payload counter, not an independent measurement of all
network traffic; initial research read another 14,182 metadata bytes.

This verification separately streamed **all five local artifacts**, including
the 2,497,280,480-byte model layer, and matched every byte count and SHA-256 against
the pinned manifest. The 859-byte installed manifest also matched its pinned
SHA-256. Native parameters and the exact license blob were verified again.
`config/ai.json` was byte-identical to `HEAD`, retaining `gemma3:1b`; its hash is
recorded in the aggregate evidence. This verification made no network requests,
downloaded no files, ran no inference, and changed no runtime settings. Synthesis
and M1 acceptance require their separate evidence; model hashes cannot prove them.
