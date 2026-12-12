from uuid import uuid4
from threading import RLock
from time import monotonic
from collections import OrderedDict
from fastapi import HTTPException
from backend.services import memory_service as memory

TTL = 3600
MAX_DOCUMENTS = 32
_cache = OrderedDict()
_lock = RLock()

def _prune():
    now = monotonic()
    for key in list(_cache):
        if _cache[key][0] <= now:
            del _cache[key]

def get(sid, session):
    with _lock:
        _prune()
        item = _cache.get((sid,str(session)))
        return item[1] if item else None

def save(sid, session, name, pages):
    with memory.transaction() as cur:
        memory.owned(cur,sid,session,True)
        with _lock:
            _prune()
            key = (sid,str(session))
            _cache.pop(key,None)
            _cache[key] = (monotonic()+TTL, {'id':str(uuid4()),'name':name,'pages':pages})
            while len(_cache)>MAX_DOCUMENTS:
                _cache.popitem(last=False)

def remove(sid, session=None):
    with _lock:
        for key in list(_cache):
            if key[0]==sid and (session is None or key[1]==str(session)):
                del _cache[key]

def metadata(doc):
    return {'id':doc['id'],'name':doc['name'],'page_count':len(doc['pages'])} if doc else None
