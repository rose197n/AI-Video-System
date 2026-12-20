"""One authorized read-only report after 18:00 UTC; never allocates compute."""
import asyncio
from datetime import datetime,timezone
from decimal import Decimal
from importlib import metadata
import json
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/'evidence'
APP='ap-R3f84gx8Yju5HS34539bhW'


async def main():
    assert metadata.version('modal')=='1.7.0'
    assert datetime.now(timezone.utc)>=datetime(2026,12,15,18,tzinfo=timezone.utc),'WAIT_FOR_CLOSED_HOUR'
    with (OUT/'stage2-billing-query.claimed').open('x') as f:f.write('One read-only query. Do not rerun after any outcome.\n');f.flush()
    from modal.client import _Client
    from modal_proto import api_pb2
    from google.protobuf.json_format import MessageToDict
    client=await _Client.from_env()
    q=api_pb2.WorkspaceBillingReportRequest(resolution='h')
    q.start_timestamp.FromDatetime(datetime(2026,12,15,17,tzinfo=timezone.utc));q.end_timestamp.FromDatetime(datetime(2026,12,15,18,tzinfo=timezone.utc))
    value=dict(schema='longcat.stage3.stage2-billing.v1',app_id=APP,read_only=True,automatic_retries=0,query_count=1,
        request=MessageToDict(q,preserving_proto_field_name=True),invoice_settlement='UNVERIFIED')
    async def collect():return [MessageToDict(x,preserving_proto_field_name=True) async for x in client._stub.WorkspaceBillingReport.unary_stream(q)]
    try:
        rows=await asyncio.wait_for(collect(),25);owned=[x for x in rows if x.get('object_id')==APP]
        value.update(query_ok=True,workspace_rows=rows,attempt_rows=owned,
            provider_reported_attempt_gross_usd=str(sum((Decimal(x['cost']) for x in owned),Decimal(0))),
            status='PROVIDER_REPORTED_CLOSED_HOUR' if owned else 'NO_USAGE_ROW_REPORTED_NOT_PROOF_OF_ZERO')
    except Exception as error:value.update(query_ok=False,error_type=type(error).__name__,status='UNVERIFIED_NO_RETRY')
    value['observed_at_utc']=datetime.now(timezone.utc).isoformat()
    (OUT/'stage2-closed-hour-billing.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8');print(json.dumps(value,indent=2))


if __name__=='__main__':asyncio.run(main())
