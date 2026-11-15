def initial_lists(payload,phase,state_exists):
 if phase=='boot' and state_exists:raise ValueError('boot state already exists; refusing reseed')
 if payload is None:
  if phase!='boot':raise ValueError('collection lost after boot; refusing recreation')
  return []
 if not isinstance(payload,list):raise ValueError('invalid list response')
 return payload
