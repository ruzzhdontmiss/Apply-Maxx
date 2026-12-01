import re

from .ai import ExtractedRequirements
from .models import CandidateFact, Job

STOP_WORDS = {"the", "and", "with", "for", "that", "this", "you", "are", "our", "will", "from", "have", "your", "job", "role"}


def requirement_terms(description: str) -> list[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z+#.-]{2,}", description.lower())
    seen: list[str] = []
    for word in words:
        if word not in STOP_WORDS and word not in seen:
            seen.append(word)
    return seen[:30]


def deterministic_match(
    job: Job,
    facts: list[CandidateFact],
    extracted: ExtractedRequirements | None = None,
    model_used: str = "deterministic",
) -> dict:
    approved = [fact for fact in facts if fact.approved]
    if extracted and extracted.required_skills:
        required_terms = [t.lower() for t in extracted.required_skills]
        preferred_terms = [t.lower() for t in extracted.preferred_skills]
    else:
        terms = requirement_terms(f"{job.title} {job.description}")
        required_terms = terms[:8]
        preferred_terms = terms[8:20]

    all_terms = list(dict.fromkeys(required_terms + preferred_terms))
    evidence = [fact for fact in approved if any(term in fact.value.lower() for term in all_terms)]

    req_hits = [term for term in required_terms if any(term in fact.value.lower() for fact in approved)]
    pref_hits = [term for term in preferred_terms if any(term in fact.value.lower() for fact in approved)]

    coverage = round((len(req_hits) / max(1, len(required_terms))) * 100)
    preferred_coverage = round((len(pref_hits) / len(preferred_terms)) * 100) if preferred_terms else 0
    score = min(100, 20 + round(coverage * 0.75))
    missing = [term for term in required_terms if term not in req_hits][:5]
    explanation = (
        f"Estimate based on {len(evidence)} approved fact(s) ({model_used}). "
        "Missing terms are unknown, not disqualifiers."
    )
    return {
        "score": score,
        "required_coverage": coverage,
        "preferred_coverage": preferred_coverage,
        "evidence_fact_ids": [f.id for f in evidence],
        "missing_terms": missing,
        "explanation": explanation,
        "policy_version": "deterministic-v1",
        "model_version": model_used,
    }
