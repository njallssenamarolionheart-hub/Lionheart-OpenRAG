"""Reproducible miniature factual audit benchmark, using synthetic documents only."""
import argparse
import json
from auditor import audit_answer,local_judge
from openrag import Passage

CASES=[
 ("direct_support","Saturn has rings.","Saturn has rings [1].","supported"),
 ("negation","Saturn has rings.","Saturn has no rings [1].","unsupported"),
 ("numerical_error","The budget is 42 dollars.","The budget is 24 dollars [1].","unsupported"),
 ("entity_swap","Ada manages the library.","Ben manages the library [1].","unsupported"),
 ("date_error","The test occurred on May 2.","The test occurred on May 3 [1].","unsupported"),
 ("correct_number","The budget is 42 dollars.","The budget is 42 dollars [1].","supported"),
 ("missing_citation","Saturn has rings.","Saturn has rings.","insufficient_citations"),
 ("invalid_citation","Saturn has rings.","Saturn has rings [9].","insufficient_citations"),
 ("unsupported_extra","The cafe serves tea.","The cafe serves tea and coffee [1].","unsupported"),
 ("conflict","Report A says 15. Report B says 20.","Both reports say 15 [1].","unsupported"),
]


def evaluate(judge):
    results=[]
    for name,evidence,answer,expected in CASES:
        hits=[(Passage("synthetic.txt",0,len(evidence),evidence),1.0)]
        r=audit_answer("Does the answer match the evidence?",answer,hits,judge)
        actual=r.get("judgment","uncertain")
        results.append({"case":name,"expected":expected,"actual":actual,"match":actual==expected,
                        "false_accept":expected!="supported" and actual=="supported"})
    return {"total":len(results),"matched":sum(r["match"] for r in results),
            "false_accepts":sum(r["false_accept"] for r in results),
            "uncertain":sum(r["actual"]=="uncertain" for r in results),"cases":results}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",required=True)
    a=p.parse_args()
    print(json.dumps(evaluate(local_judge(a.model)),indent=2))


if __name__=="__main__":
    main()
