"""One remote installation claim. Never retry an ambiguous claim RPC."""
import time

def consume(claims,key,expires_at,runtime_fingerprint):
    if time.time()>=expires_at:raise ValueError('REMOTE_DEADLINE_EXPIRED')
    if not claims.put(key,dict(state='CONSUMED',expires_at=expires_at,runtime_fingerprint=runtime_fingerprint),skip_if_exists=True):
        raise ValueError('REMOTE_INSTALL_ALREADY_CONSUMED')
    if time.time()>=expires_at:raise ValueError('REMOTE_DEADLINE_EXPIRED_AFTER_CLAIM')
