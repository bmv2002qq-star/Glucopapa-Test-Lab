"""Pure response serializer, not an HTTP server or verified target adapter."""
def serialize_window(fixture, count):
    if type(count) is not int or not 1<=count<=288: raise ValueError('count must be 1..288')
    if fixture.get('synthetic') is not True or fixture.get('unit')!='mg/dL': raise ValueError('synthetic mg/dL required')
    return [{'type':'sgv','date':p['timestamp'],'sgv':p['mgdl']} for p in reversed(fixture['points'][-count:])]
