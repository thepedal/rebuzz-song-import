import xml.etree.ElementTree as ET
def machines(r):
    out=[]
    for m in r.find("Machines"):
        g=lambda t:(m.findtext(t) or "")
        out.append(dict(name=g("Name"),lib=g("Library"),ed=g("EditorMachine"),type=g("Type"),x=g("X"),y=g("Y"),npat=len(m.find("Patterns")),el=m))
    return out
def conns(r):
    out=[]
    for c in r.find("MachineConnections"):
        g=lambda t:(c.findtext(t) or "").strip()
        out.append(dict(src=g("Source"),dst=g("Destination"),amp=g("Amp"),pan=g("Pan"),sc=g("SourceChannel"),dc=g("DestinationChannel"),el=c))
    return out
def params(el):
    """{(groupType, paramName, track): value}, plus trackcounts"""
    d={}; tc={}
    for g in el.find('ParameterGroups'):
        gt=g.findtext('Type'); tc[gt]=g.findtext('TrackCount')
        for p in g.find('Parameters'):
            nm=p.findtext('Name')
            for v in p.find('Values'):
                d[(gt,nm,v.findtext('Track'))]=v.findtext('Value')
    return d,tc
