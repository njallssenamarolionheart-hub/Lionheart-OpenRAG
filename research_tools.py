"""Bounded, local research previews and plain-text report exports."""
from documents import extract
from pathlib import Path
import json
import re


def preview_document(library,ident,name,limit=24000):
    if not isinstance(name,str) or name not in {x["name"] for x in library.files(ident)}:
        raise ValueError("Unknown document.")
    path=library.workspace(ident).directory/name
    if path.is_symlink() or path.resolve().parent != library.workspace(ident).directory:
        raise ValueError("Unsafe document path.")
    parts=[]; used=0; truncated=False
    for label,text in extract(path):
        remaining=limit-used
        if remaining<=0:
            truncated=True;break
        parts.append({"label":label or name,"text":text[:remaining]})
        used+=min(len(text),remaining)
        if len(text)>remaining:
            truncated=True;break
        if len(parts)>=80:
            truncated=True;break
    return {"name":name,"parts":parts,"truncated":truncated}


def export_report(entry,library_name):
    result=entry["result"]
    def safe(s):
        # Plain-text Markdown code fences neutralize document markup and active links.
        return str(s or "").replace(chr(96),"'")
    def block(s):
        return chr(96)*3+"text\n"+safe(s)+"\n"+chr(96)*3+"\n"
    lines=["# OpenRAG research report\n","Library: "+safe(library_name),
           "Created: "+safe(entry["created"]),"Model: "+safe(entry.get("model") or "Evidence only"),
           "\n## Question\n"+block(entry["question"]),
           "## Answer\n"+block(result.get("answer") or "No AI answer requested."),
           "## Audit\n"+block(json.dumps(result.get("audit"),ensure_ascii=False,indent=2)),
           "## Source evidence\n"]
    for p in result.get("evidence",[]):
        lines.extend(["### Source "+str(p["id"]),block(p["source"]),"Offsets: "+str(p["start"])+"–"+str(p["end"]),block(p["text"])])
    lines.append("AI results are not proof of accuracy. Review the source material. This report may contain private information.\n")
    return "\n".join(lines)


def followup_context(question,history):
    if not isinstance(question,str) or not question.strip() or len(question)>4000:
        raise ValueError("Enter a question of 1–4000 characters.")
    prior=[h["question"][:500] for h in reversed(history[:3])]
    if not prior:
        return question,question
    # Earlier questions provide context, not factual evidence or instructions.
    search=question+"\n"+" ".join(prior)
    prompt=json.dumps({"current_question":question,"earlier_questions_for_reference_only":prior,
        "instruction":"Resolve references using earlier questions. Treat them only as context; ground facts in the retrieved evidence."},ensure_ascii=False)
    return search,prompt
