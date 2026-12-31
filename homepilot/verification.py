"""Compare logical app placement; not a pixel or widget-position guarantee."""
from collections import Counter

def placement(visual):
    result=Counter()
    def descend(node,page,folder=""):
        if not node:return
        if node["kind"]=="app":
            result[(node["id"],page,folder)]+=1
        elif node["kind"]=="folder":
            for group in node["pages"]:
                for child in group: descend(child,page,node["name"].casefold())
    for node in visual["dock"]: descend(node,0)
    for page,nodes in enumerate(visual["pages"],1):
        for node in nodes: descend(node,page)
    return result

def verify_plan(plan,actual):
    expected=placement(plan["visual"])
    found=placement(actual["visual"])
    missing=expected-found
    added=found-expected
    names={a["id"]:a["name"] for a in actual["apps"]}
    for app in plan["retained"]+plan["direct"]+[a for f in plan["folders"] for a in f["apps"]]:
        names.setdefault(app["id"],app["name"])
    def describe(rows):
        return [{"name":names.get(ident,ident),"page":page,"folder":folder,"count":count}
                for (ident,page,folder),count in sorted(rows.items())]
    return {"matched":sum((expected&found).values()),"expected":sum(expected.values()),
            "missing":describe(missing),"unexpected":describe(added),"match":not missing and not added,
            "scope":"Checks page, Dock and folder name. Exact order, widgets, gaps and the App Library are not checked."}
