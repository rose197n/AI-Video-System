"""After a real attempt, verify termination and query its single closed billing interval."""
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from types import SimpleNamespace

from . import core as c


async def reconcile(directory, billing):
    from .backend import Backend
    from google.protobuf.empty_pb2 import Empty
    from google.protobuf.json_format import MessageToDict
    from modal.client import _Client
    from modal_proto import api_pb2 as pb

    plan=c.read(directory/'plan.json')
    authorization=c.read(directory/'authorization.local.json')
    res=c.read(directory/'resource.json')
    c.require(plan['schema']==c.NAME and authorization['fingerprint']==plan['fingerprint']
              and res['image_id']==plan['image_id'] and isinstance(res.get('app_id'),str)
              and re.fullmatch(r'ap-[A-Za-z0-9]+',res['app_id']),'STAGE5_EXECUTION_RECEIPT_REQUIRED')
    backend=Backend({},directory)
    backend.pb,backend.convert=pb,MessageToDict
    backend.client=await _Client.from_env()
    ws=await backend.rpc('WorkspaceNameLookup',Empty())
    c.require(ws.username==plan['workspace'],'WORKSPACE_MISMATCH')
    backend.app=SimpleNamespace(app_id=res['app_id'])
    life=await backend.rpc('AppGetLifecycle',pb.AppGetLifecycleRequest(app_id=res['app_id']))
    c.require(life.lifecycle.created_at>0,'PROVIDER_APP_TIMESTAMP_REQUIRED')
    backend.started=datetime.fromtimestamp(life.lifecycle.created_at,timezone.utc)
    backend.tasks=set(res.get('observed',{}).get('terminal_tasks',{}))
    receipt=directory/'video'/'receipt.json'
    if receipt.is_file():
        backend.tasks.add(c.read(receipt)['task_id'])
    state=await asyncio.wait_for(backend.status(),plan['profile']['status_s'])
    stamp=datetime.now(timezone.utc)
    value=dict(app_id=res['app_id'],observed_at_utc=stamp.isoformat(),termination=state,
               provider=backend.observed)
    c.atomic(directory/('termination-'+stamp.strftime('%Y%m%dT%H%M%SZ')+'.json'),value)
    if billing:
        stopped=backend.observed['lifecycle']['lifecycle'].get('stopped_at',0)
        c.require(state=='STOPPED' and stopped>0,'VERIFIED_STOP_REQUIRED_FOR_BILLING')
        lower=backend.started.replace(minute=0,second=0,microsecond=0)
        upper=datetime.fromtimestamp(stopped,timezone.utc).replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
        c.require(stamp>=upper,'WAIT_FOR_CLOSED_HOUR')
        with (directory/'closed-hour-billing.claimed').open('x',encoding='utf8') as claim:
            claim.write(res['app_id']+'\n')
        query=pb.WorkspaceBillingReportRequest(resolution='h',app_ids=[res['app_id']])
        query.start_timestamp.FromDatetime(lower)
        query.end_timestamp.FromDatetime(upper)
        async def collect():
            return [MessageToDict(row,preserving_proto_field_name=True) async for row in
                    backend.client._stub.WorkspaceBillingReport.unary_stream(query)]
        bill=dict(app_id=res['app_id'],request=MessageToDict(query,preserving_proto_field_name=True),
                  observed_at_utc=datetime.now(timezone.utc).isoformat(),invoice_settlement='UNVERIFIED',
                  query_count=1)
        try:
            rows=await asyncio.wait_for(collect(),plan['profile']['billing_s'])
            owned=[r for r in rows if r.get('object_id')==res['app_id'] and r.get('environment_name')==plan['environment']]
            gross=sum((Decimal(r['cost']) for r in owned),Decimal(0))
            bill.update(rows=owned,provider_reported_gross_usd=str(gross) if owned else None,
                        within_ceiling=gross<=Decimal(plan['max_gross_usd']) if owned else None)
        except Exception as exc:
            bill.update(query_ok=False,error=type(exc).__name__)
        c.atomic(directory/'closed-hour-billing.json',bill)
        value['billing']=bill
    return value


if __name__=='__main__':
    from importlib.metadata import version
    from modal._utils.async_utils import synchronizer
    parser=argparse.ArgumentParser()
    parser.add_argument('claim_key')
    parser.add_argument('--billing',action='store_true')
    args=parser.parse_args()
    c.require(version('modal')=='1.7.0' and re.fullmatch(r'[a-f0-9]{64}',args.claim_key),'INVALID_EXECUTION_ID_OR_SDK')
    dest=c.ROOT/'outputs'/args.claim_key
    c.require(dest.is_dir() and dest.resolve()==dest.absolute(),'INVALID_EXECUTION_PATH')
    print(json.dumps(synchronizer.create_blocking(reconcile)(dest,args.billing),sort_keys=True,indent=2))
