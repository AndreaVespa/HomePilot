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
            return {"kind":"protected","ref":ref,"name":special["name"],**({"widget":special["widget"]} if "widget" in special else {})}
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
        widget_page=any(node and node.get("widget") for node in page)
        for node in page:
            children=list(_descendants(node))
            if widget_page or any(c["kind"]=="protected" or c["ref"] in pinned for c in children):
                result.update(c["ref"] for c in children if c["kind"]=="app")
    return result

def make_proposal_visual(visual, folders, retained, direct=(), priority_refs=()):
    locked={a["ref"] for a in retained}
    capacity=visual["capacity"]
    pages=[]
    deferred=[]
    widget_pages=[]
    for page in visual["pages"]:
        cells=[None]*capacity
        if any(node and node.get("widget") for node in page):
            widget_pages.append(len(pages))
            cells[:len(page)]=deepcopy(page)
            pages.append(cells)
            continue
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
        slot=next(((p,i) for p,page in enumerate(pages) if p not in widget_pages for i,cell in enumerate(page) if cell is None),None)
        if slot is None:
            pages.append([None]*capacity);slot=(len(pages)-1,0)
        pages[slot[0]][slot[1]]=folder
    # Keep any page that contains anchored content; only discard trailing blank pages.
    while len(pages)>1 and all(cell is None for cell in pages[-1]):
        pages.pop()
    return {"dock":deepcopy(visual["dock"]),"pages":pages,"capacity":capacity,"columns":visual["columns"],"deferred":deferred,"widget_pages":widget_pages}

def move_preview(plan, page_index, source_index, target_index):
    """Swap two slots on a single simulated page, never move anchored content."""
    indices=(page_index,source_index,target_index)
    if any(type(x) is not int or x<0 for x in indices):
        raise ValueError("Posizione non valida.")
    pages=plan["visual"]["pages"]
    if page_index>=len(pages) or max(source_index,target_index)>=len(pages[page_index]):
        raise ValueError("Posizione fuori dalla pagina.")
    if page_index in plan["visual"].get("widget_pages",[]): raise ValueError("Pagina widget mantenuta.")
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

def make_themed_visual(visual, folders, retained, direct, themes, priority_refs):
    """Allocate coherent pages at a relaxed density; retain fixed pages exactly."""
    result=make_proposal_visual(visual,[],retained,[])
    capacity=result["capacity"]
    pages=result["pages"]
    names=["Widget · pagina mantenuta" if i in result["widget_pages"] else "Posizioni mantenute" if any(p) else "" for i,p in enumerate(pages)]
    by_ref={a["ref"]:{"kind":"app","name":a["name"],"id":a["id"],"ref":a["ref"]} for a in direct}
    folder_nodes={}
    for i,folder in enumerate(folders):
        folder_nodes[i]={"kind":"folder","ref":f"suggested-{i}","name":folder["name"],
            "pages":[[{"kind":"app","name":a["name"],"id":a["id"],"ref":a["ref"]} for a in group] for group in folder["folder_pages"]]}
    def add(title,nodes):
        # 16 positions maximum for a page of newly planned items, with
        # breathing room; don't mix unrelated themes just to fill a page.
        limit=min(16,capacity)
        for offset in range(0,len(nodes),limit):
            chunk=nodes[offset:offset+limit]
            index=next((i for i,p in enumerate(pages) if not any(p)),len(pages))
            label=title if offset==0 else f"{title} · {offset//limit+1}"
            cells=chunk+[None]*(capacity-len(chunk))
            if index==len(pages): pages.append(cells);names.append(label)
            else: pages[index]=cells;names[index]=label
    quick=[by_ref[a["ref"]] for a in direct if a["ref"] in priority_refs]
    for index,(title,refs,folder_indices) in enumerate(themes):
        # Keep category groups adjacent in the page; no mystery catch-all.
        nodes=[by_ref[ref] for ref in refs]+[folder_nodes[i] for i in folder_indices]
        if index==0 and quick: nodes=quick+nodes;title="Quotidiano · rapide"
        add(title,nodes)
    result["page_titles"]=[name or "Pagina mantenuta" for name in names]
    return result

def make_designed_visual(visual,retained,designed):
    """Place explicit AI pages only in available positions; keep anchors at original indices."""
    result=make_proposal_visual(visual,[],retained,[])
    capacity=result["capacity"]
    pages=result["pages"]
    titles=["Widget · pagina mantenuta" if i in result["widget_pages"] else "Posizioni mantenute" if any(p) else "" for i,p in enumerate(pages)]
    for title,nodes in designed:
        if len(nodes)>capacity:
            raise ValueError("La pagina progettata supera la capacità della Home.")
        cells=nodes+[None]*(capacity-len(nodes))
        index=next((i for i,p in enumerate(pages) if not any(p)),len(pages))
        if index==len(pages):
            pages.append(cells);titles.append(title)
        else:
            pages[index]=cells;titles[index]=title
    result["page_titles"]=[name or "Pagina mantenuta" for name in titles]
    return result
