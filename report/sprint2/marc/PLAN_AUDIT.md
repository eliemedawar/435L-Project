# Marc Bteich — Sprint II follow-up audit

The newly available SPRINT2_PLAN.md was read in full during this audit, along with all six pages of the official Sprint II PDF, PROMPT_S2_MARC.md and the instructor's clarification. The plan was **not noticed or read during the original implementation** after earlier checks found it missing. That limitation is now disclosed in the report rather than continuing to describe the plan as unavailable.

The official PDF and instructor clarification take priority. This audit corrects actual mismatches without repeating valid runtime demonstrations or altering teammates' work. Source-file hashes are recorded in `evidence/plan_audit.json`; instruction contents are not copied into Git.

## Corrections made

1. Moved each service's existing `build_app`, `seed` and `workload` functions into `profiling/workload.py`. `run_profiles.py` remains the shared `common.profiling.run_all` entry point. AST comparison proves the functions were moved unchanged. Each service then seeded 3,000 records and completed the same 50 real statistics requests on a temporary database. Historical before/after measurements remain unchanged.
2. Changed `SECTIONS.md` to the plan's exact chapter headings and `[[img:NAME]]` image tags, retaining the existing manifest format. Elie's builder was not edited. Its generated review draft embeds every Marc figure without missing images or truncated captures.
3. Corrected report statements about plan availability and explicitly documented the local/remote branch distinction. Added individual profiler explanations, the genuine `make profile` command captures and actual generated package-metadata screenshots. The memory discussion explicitly states that the final traces show no measurable within-method RSS growth at their resolution.
4. Refreshed the genuine GitHub Sprint II history capture with the audit correction commit visible. Regenerated the contribution and updated its automatic Word TOC. Preserved the separate Sprint I history capture.

## Requirement checklist

| Requirement | Assets | Threats | Vulnerabilities | Verification |
|---|---|---|---|---|
| 1. PyBuilder, metadata/dependencies/tasks; nine Make targets | Complete | Complete | Complete | All targets have actual exit-0 logs; build/package success, archive contents and metadata are included in the report |
| 2. Isolated pytest, fixtures, exceptions, success/failure/boundaries | Complete | Complete | Complete | Audit rerun: 41 / 58 / 49 tests respectively; 148 passed, 0 failed, 0 skipped |
| 3. Docker image, ports/config, network, persistence, Compose, logs and lifecycle | Complete | Complete | Complete | Existing genuine root-context builds, container status/logs/port mappings, stop/start and persistent-data evidence retained |
| 4. Real workload, cProfile, line, memory, coverage, three opportunities and before/after optimization | Complete | Complete | Complete | Matching workload functions and smoke execution verified; genuine baseline/intermediate/final reports retained; coverage 94% / 88% / 96% |
| 5. 400, 401, 403, 404, 500 and 503 with request/body/status visible | Complete | Complete | Complete | Existing Newman evidence: 21 requests and 42 passing assertions; all six codes verified for every service; plan accepts Newman |
| 6. External threat-intelligence feed | — | Complete | — | Separate mock container; real retrieval, normalization, attribution, invalid-data rejection, timeout and unavailable-provider evidence |
| 6. Caching | Complete | — | — | Hits/misses, update/delete invalidation, authorization preservation and measured 25.6% lower median HTTP response time; process-local TTL limitations disclosed |
| 6. Database indexing | Complete | Complete | Complete | ORM/schema declarations, additive idempotent migration, repeated container execution, row preservation, EXPLAIN plans and real service query measurements |

The last full combined pytest run passed 286 cases, including Elie's suites. The existing separate legacy regression passed 34 cases. Only the affected owned suites and moved workload entry points were rerun for this audit; unrelated builds, benchmarks and teammates' tests were not repeated.

## Report and evidence verification

- 111 referenced figures are embedded as 117 image parts; the extra parts are readable slices of taller captures. The contribution has 30 generated TOC entries.
- `audit_requirements.py` verifies all 105 mandatory figure names in its matrix, every referenced file and caption, image hashes and the actual embedded image bytes/slices inside the Word package. It also verifies that no figure would exceed the unchanged team builder's three-slice limit.
- Required HTTP figures show actual request headers/body, response JSON and returned status; tokens are redacted. No source-code screenshot is substituted for execution.
- Both actual GitHub history screenshots are embedded in the report itself, alongside the Git explanation. Local tag/history execution captures are embedded too.
- All nine Make targets per service have retained execution logs. Generated coverage reports, profiler output, archive contents and package metadata have corresponding figures.
- Enhancement figures appear beside their design/demonstration/results explanations; limitations, tool references and AI-use disclosure are included.
- Elie's unchanged team builder was executed as a compatibility check. It embeds the same 117 image parts. Its review draft still has visible missing-contributor placeholders; it is not a final Moodle submission.
- Hash verification confirms that `database/sidrms.db` and all original Sprint I reports remain unchanged. `common/`, teammate service paths and Elie's report files are unchanged from the verified remote main.

## Exact Git state and publication

- Local working branch: `sprint2`, created from the verified `sprint1-final` baseline and then fast-forwarded to the team's Sprint II infrastructure.
- Pushed branch: **`s2/marc-engineering`**.
- Draft PR: **https://github.com/eliemedawar/435L-Project/pull/3**, targeting **`main`**, as the plan specifies.
- **No remote branch named `sprint2` exists.** `sprint2-zoulfikar` is a different branch. No shared `sprint2` branch was silently created or pushed; coordinate that publication with Elie if a shared remote branch is needed.
- Published annotated tag: `sprint1-final`, resolving to **e639228053fa6588ca9091fca1b3defeaa5c1a18**, the last Sprint I commit and direct parent of the first Sprint II change.
- No merge, force push, or push to `main` or a teammate-owned branch was performed. `evidence/plan_audit_git.txt` records the actual remote-ref inspection at the audit checkpoint.

## Instruction files

SPRINT2_PLAN.md, both supplied Marc/instructor instruction files and the PDF brief stay outside the repository in the parent project folder. `.git/info/exclude` also excludes their names if copied into the checkout. The audit verified those exclusions and checked that none is tracked. Other pre-existing prompt/brief exclusions remain in place.

## Still requires human/team attention

- **CREATES:** no genuine Sprint I attendance proof was found. Attendance remains unverified/outstanding; use `CREATES_HANDOFF.md` to resolve it with the course/CREATES team. No attendance or approval is claimed.
- **Team report and Moodle:** Elie owns final report assembly and the one-time Moodle upload. Obtain the other contributors' sections, regenerate/update the combined TOC, use `Elie Medawar-Marc Bteich-Zoulfikar Shokor-Sprint2.docx`, include the unchanged Sprint I Word report, names/repository text file and history screenshots, and ensure TAs can access the repository. Do not submit the placeholder review draft or a ZIP.
- **Review/demo:** Marc must understand and review the implementation and AI-use disclosure before submission/demo.
- **Existing database deployment:** the original database was intentionally untouched. If the team deploys that older database with Elie's new Users MFA model, coordinate his additive MFA migration; Marc's index migration does not modify teammate-owned account fields.
