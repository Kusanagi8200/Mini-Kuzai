# V85 external rights and privacy review — 001

Date: 2026-12-19. **Review completed; clearance not established.** This is an evidence review, not a legal opinion, a license grant, or an execution authorization. It is bound to the exact frozen dataset revision and selection digest in [the review JSON](../config/v85-external-rights-review-001.json).

## Findings

The earlier hosted reconstruction verified 165/165 frozen content hashes and four TRAIN shard byte hashes. That evidence establishes identity, not ownership or permission. The [small dataset card](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk) declares Apache-2.0, while the [parent dataset card](https://huggingface.co/datasets/HuggingFaceTB/smoltalk#license) distinguishes newly generated data from pre-existing components with their own terms.

| Frozen component | Selected records | Declared related license or issue | Decision |
| --- | ---: | --- | --- |
| smol-magpie-ultra-short | 107 | Apache-2.0 declared for the parent generated component; [Llama 3.1 terms](https://huggingface.co/meta-llama/Llama-3.1-405B-Instruct/blob/main/LICENSE) require consideration before future model-related work | Exact lineage/terms unverified |
| openhermes-50k | 43 | [OpenHermes-2.5](https://huggingface.co/datasets/teknium/OpenHermes-2.5) is a compilation; its [maintainer discussion](https://huggingface.co/datasets/teknium/OpenHermes-2.5/discussions/9) refers users to the constituent source licenses | No uniform clearance |
| explore-instruct-rewrite | 6 | [CC BY-NC 4.0 declared](https://huggingface.co/datasets/Wanfq/Explore_Instruct_Rewriting_32k); [license text](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en) | Noncommercial scope and exact lineage still to confirm |
| self-oss-instruct | 9 | [ODC-BY declared](https://huggingface.co/datasets/bigcode/self-oss-instruct-sc2-exec-filter-50k); [license text](https://opendatacommons.org/licenses/by/1-0/) applies to database rights, not all individual content rights | Exact lineage/content rights unresolved |

The current cards corroborate the prior metadata review; they are not newly pinned exact upstream revisions for these individual records. None of the 165 records has been classified for privacy in this review. A synthetic label does not prove that the underlying text contains no personal data. The proposed job stages four complete TRAIN shards (460341 rows in historical metadata), not just the 165 selected rows. Incidental row-group decoding and ephemeral hosted processing must be covered by the rights/privacy decision. No raw records, locators, per-record hashes or upstream corpus files were accessed by this review.

## Potential paths to clearance

- Identify exact original source/revision and applicable rights for the selected records and the full shard staging, including any rights reservations; obtain documented permission or another applicable basis.
- A text-and-data-mining basis is a possibility to assess, not a conclusion. [EU Directive 2019/790, arts. 3–4](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A32019L0790) and [French CPI L122-5-3](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044363192) set conditions on eligibility, lawful access, rights reservations, storage and deletion. The research-organization exception is not assumed to apply to an independent project. The general exception requires an actual scope/reservation/applicable-jurisdiction analysis, including hosted execution.
- Assess privacy separately, including personal-data presence, lawful basis if applicable, safeguards/retention, controller responsibilities and applicable hosting/transfer conditions. [CNIL guidance](https://cnil.fr/fr/base-legale-interet-legitime-developpement-systeme) explains that legitimate interest has conditions; public availability is not blanket permission.
- Retain the frozen 272-conversation protocol only if the exact original selection and staging are cleared. Otherwise explicitly approve a separate controlled-only or replacement-data protocol with new invariants. Neither is historical V85 parity.

## Operational ruling

The START discussion and reviewed runtime do not override the rights gate. No scientific authorization file or locator secret is created. The blocked review JSON occupies the expected rights-evidence path intentionally: its status and flags cannot satisfy the execution gate.

A separate synthetic regression exercises the historical traversal at the frozen structural cardinalities without using any original conversation or tokenizer artifact. It is engineering evidence only, not a measurement of the historical corpus.

NEXT_ACTION=OBTAIN_EXACT_SOURCE_RIGHTS_AND_PRIVACY_EVIDENCE_OR_SELECT_NEW_PROTOCOL
