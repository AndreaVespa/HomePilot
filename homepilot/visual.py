"""Visual-only tree of SpringBoard pages. Never serializes a writable icon state."""
from copy import deepcopy

def make_visual(raw, apps, protected):
    app_by_ref={a["ref"]:a for a in apps}
    protected_by_ref={a["ref"]:a for a in protected}

    def node(item, path):
        ref=".".join(map(str,path))
        if ref in app_by_ref:
            app=app_by_ref[ref]
            return {"kind":"app","ref":ref,"id":app["id"],"name":app["name"]}
        if ref in protected_by_ref:
            special=protected_by_ref[ref]
            return {"kind":"protected","ref":ref,"name":special["name"]}
        if isinstance(item,dict) and item.get("listType")=="folder":
            return {"kind":"folder","ref":ref,"name":str(item.get("displayName") or "Cartella"),
                    "pages":[[node(child,path+[i,j]) for j,child in enumerate(page)]
                             for i,page in enumerate(item["iconLists"])]}
        return {"kind":"protected","ref":ref,"name":"Elemento non interpretato"}
    return {"dock":[node(item,[0,i]) for i,item in enumerate(raw[0])],
            "pages":[[node(item,[p,i]) for i,item in enumerate(page)] for p,page in enumerate(raw[1:],1)],
            "columns":4,"capacity":max([24]+[len(page) for page in raw[1:]])}

def _descendants(node):
    if not node: return
    yield node
    if node["kind"]=="folder":
        for page in node["pages"]:
            for child in page:
                yield from _descendants(child)

def anchored_refs(visual, pinned):
    """Keep original folders whole if they contain pinned or special elements."""
    result=set(pinned)
    for page in visual["pages"]:
        for node in page:
            children=list(_descendants(node))
            if any(c["kind"]=="protected" or c["ref"] in pinned for c in children):
                result.update(c["ref"] for c in children if c["kind"]=="app")
    return result

def make_proposal_visual(visual, folders, retained, direct=(), priority_refs=()):
    locked={a["ref"] for a in retained}
    capacity=visual["capacity"]
    pages=[]
    deferred=[]
    for page in visual["pages"]:
        cells=[None]*capacity
        for i,node in enumerate(page):
            # A standalone unknown/widget is not an app icon. Its size, type and
            # coordinates cannot be inferred reliably from the legacy icon state.
            # Keep it in a separate review list, not in the proposed app grid.
            if node and node["kind"]=="protected":
                deferred.append(deepcopy(node))
                continue
            children=list(_descendants(node))
            if any(c["kind"]=="protected" or c["ref"] in locked for c in children):
                cells[i]=deepcopy(node)
        pages.append(cells)
    if not pages: pages=[[None]*capacity]
    def as_node(a): return {"kind":"app","name":a["name"],"id":a["id"],"ref":a["ref"]}
    suggested=[as_node(a) for a in direct if a["ref"] in priority_refs]
    for index,folder in enumerate(folders):
        suggested.append({"kind":"folder","ref":f"suggested-{index}","name":folder["name"],
                          "pages":[[as_node(a) for a in page] for page in folder["folder_pages"]]})
    # Leave unique and uncertain apps directly accessible rather than inventing a mixed catch-all folder.
    suggested.extend(as_node(a) for a in direct if a["ref"] not in priority_refs)
    for folder in suggested:
        slot=next(((p,i) for p,page in enumerate(pages) for i,cell in enumerate(page) if cell is None),None)
        if slot is None:
            pages.append([None]*capacity);slot=(len(pages)-1,0)
        pages[slot[0]][slot[1]]=folder
    # Keep any page that contains anchored content; only discard trailing blank pages.
    while len(pages)>1 and all(cell is None for cell in pages[-1]):
        pages.pop()
    return {"dock":deepcopy(visual["dock"]),"pages":pages,"capacity":capacity,"columns":visual["columns"],"deferred":deferred}

def move_preview(plan, page_index, source_index, target_index):
    """Swap two slots on a single simulated page, never move anchored content."""
    indices=(page_index,source_index,target_index)
    if any(type(x) is not int or x<0 for x in indices):
        raise ValueError("Posizione non valida.")
    pages=plan["visual"]["pages"]
    if page_index>=len(pages) or max(source_index,target_index)>=len(pages[page_index]):
        raise ValueError("Posizione fuori dalla pagina.")
    page=pages[page_index]
    movable={a["ref"] for a in plan["direct"]}
    movable.update(f"suggested-{i}" for i in range(len(plan["folders"])))
    source,target=page[source_index],page[target_index]
    if not source or source["ref"] not in movable or (target and target["ref"] not in movable):
        raise ValueError("Gli elementi ancorati non possono essere spostati.")
    revised=deepcopy(plan)
    slots=revised["visual"]["pages"][page_index]
    slots[source_index],slots[target_index]=slots[target_index],slots[source_index]
    return revised
