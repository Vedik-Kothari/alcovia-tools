import re

from .tools import normalize, project

# Only distinctive terms trigger a match. Generic words like "session" are
# useful for ranking but cannot establish relevance by themselves.
ALIASES = {
    "reschedule": r"reschedul\w*|rebook\w*|(?:move|shift|change|postpone).{0,32}(?:sessions?|appointment|booking)|session (?:time change|rescheduling)",
    "refund": r"refund\w*|money back",
    "long": r"duration|length|minutes|how long|lasts?",
    "misses": r"miss(?:ed|ing|es)?|no show",
    "contact": r"contact|reach|message|reply|respond",
    "report": r"reports?|monthly update",
    "download": r"download|install",
    "workshops": r"workshops?",
    "change": r"change|switch|different|replace",
    "paused": r"paus\w*|put on hold|freeze",
    "roadmap": r"roadmaps?",
    "tracked": r"track\w*|measured|recorded",
    "payment": r"pay|payments?|upi|instal+ments?|net banking|credit card",
    "sibling": r"siblings?|second child",
    "winter": r"winter break|winter holidays?|holiday break|christmas break|year end break",
    "protected": r"privacy|protected|data protection|(?:see|access).{0,18}data|student data",
    "retention": r"retention|renewal|coach discount",
    "escalation": r"escalations?|sla",
    "whatsapp": r"whatsapp|support hours",
    "certificate": r"certificates?|certification",
    "university": r"(?:university|college) (?:applications?|admissions?)|apply to (?:college|university)",
}
CONTEXT = {
    "long": {"session", "sessions", "check"},
    "misses": {"session", "sessions", "class", "appointment"},
    "change": {"mentor", "mentors"},
    "contact": {"coach", "coaches"},
    "tracked": {"progress"},
}


def search_faqs(store, call, args, allowed):
    latest = {}
    for faq in store.faqs:
        if faq["audience"] != "all" and not (
            faq["audience"] == "internal" and call.role == "coach"
        ):
            continue
        key = (faq["audience"], normalize(faq["question"]))
        if key not in latest or faq["updated_at"] > latest[key]["updated_at"]:
            latest[key] = faq

    query = " ".join(re.findall(r"\w+", args.query.casefold()))
    words = set(query.split())
    topics = {
        term
        for term, pattern in ALIASES.items()
        if re.search(rf"\b(?:{pattern})\b", query)
        and (term not in CONTEXT or words & CONTEXT[term])
    }
    overview = re.fullmatch(
        r"(?:what is (?:the )?)?(?:alcovia(?: program(?:me)?)?|program(?:me)?)", query
    )
    if "reschedule" in topics:
        topics.discard("change")
    matches = []
    for faq in latest.values():
        question = " ".join(re.findall(r"\w+", faq["question"].casefold()))
        tokens = set(question.split())
        if query == question:
            return {"results": [project(faq, "faq_id", "question", "answer", "updated_at")]}
        if topics & tokens or (overview and {"alcovia", "programme"} <= tokens):
            score = (len(tokens & words), faq["updated_at"])
            matches.append((score, project(faq, "faq_id", "question", "answer", "updated_at")))
    matches.sort(key=lambda item: item[0], reverse=True)
    return {"results": [row for _, row in matches]}
