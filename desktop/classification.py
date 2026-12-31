"""Post-race only. Source flags take precedence over the finishing order."""
from season import feed
def final_result(session,driver):
    rows=[r for r in feed(session,"session_result") if str(r["driver_number"])==driver]
    if len(rows)!=1:return "Unavailable"
    r=rows[0]
    label=next((k.upper() for k in ("dsq","dns","dnf") if r.get(k)),None)
    if label is None:label="P"+str(r["position"]) if r.get("position") else "Unclassified"
    n=r.get("number_of_laps")
    return label+(" · "+str(n)+" laps" if n is not None else "")
