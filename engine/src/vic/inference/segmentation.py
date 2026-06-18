"""Page → endpoint candidates, via one LLM call per document."""

from __future__ import annotations

from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from ..crawler.models import CrawledDocument
from .models import EndpointCandidate, EvidenceItem, FieldCandidate, ParamCandidate
from .schemas import SEGMENTATION_SCHEMA

_SYSTEM = (
    "You are an API documentation analyst. Extract REST endpoints from the page precisely. "
    "Only report endpoints supported by the text. The 'path' is the URL path component ONLY: "
    "it must start with '/' and must never contain the scheme or host (e.g. for "
    "'https://api.agify.io?name=bob' the path is '/', not '/agify.io'). For an endpoint that is "
    "the API root with only query parameters, use '/'. Put query-string parameters in "
    "'parameters' with location 'query', never in the path. Set evidence_type to 'code_sample' "
    "when a code or cURL sample shows the call, otherwise 'prose'. Copy a short verbatim "
    "source_quote."
)
_MAX_TEXT = 6000
_MAX_SAMPLES = 20


def _build_prompt(doc: CrawledDocument) -> str:
    samples = "\n---\n".join(doc.code_samples[:_MAX_SAMPLES])
    return (
        f"URL: {doc.url}\n\n"
        f"PAGE TEXT (truncated):\n{doc.text[:_MAX_TEXT]}\n\n"
        f"CODE SAMPLES:\n{samples}"
    )


async def segment_document(
    llm: LLMClient, doc: CrawledDocument, budget: Budget
) -> list[EndpointCandidate]:
    data, usage = await llm.generate_json(
        system=_SYSTEM, prompt=_build_prompt(doc), schema=SEGMENTATION_SCHEMA, tier="smart"
    )
    budget.charge_llm(usage.cost_usd)

    candidates: list[EndpointCandidate] = []
    for e in data.get("endpoints", []):
        evidence_type = e.get("evidence_type", "prose")
        evidence = EvidenceItem(
            evidence_type=evidence_type,
            source_url=doc.url,
            source_quote=(e.get("source_quote") or "")[:500],
            llm_confidence=0.85 if evidence_type == "code_sample" else 0.5,
            page_screenshot_s3_key=doc.s3_key_screenshot,
        )
        candidates.append(
            EndpointCandidate(
                method=str(e["method"]).upper(),
                path=e["path"],
                summary=e.get("summary", ""),
                parameters=[
                    ParamCandidate(
                        name=p["name"],
                        location=p.get("location", "query"),
                        required=bool(p.get("required", False)),
                        type=p.get("type", "string"),
                        description=p.get("description", ""),
                    )
                    for p in e.get("parameters", [])
                ],
                request_fields=[
                    FieldCandidate(name=f["name"], type=f.get("type", "string"),
                                   required=bool(f.get("required", False)))
                    for f in e.get("request_fields", [])
                ],
                response_fields=[
                    FieldCandidate(name=f["name"], type=f.get("type", "string"),
                                   nullable=bool(f.get("nullable", False)))
                    for f in e.get("response_fields", [])
                ],
                evidence=[evidence],
            )
        )
    return candidates
