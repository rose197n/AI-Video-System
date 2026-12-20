"""One read-only Stage 3 commit-recovery report after 07:00 UTC; never retries."""
import asyncio
from datetime import datetime,timezone
from decimal import Decimal
from importlib import metadata
import json
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/'evidence'
APP='ap-AnsBQ1BvfMgFMZEH4EuVzr'
CLAIM=OUT/'stage3-commit-recovery-billing.claimed'
EVIDENCE=OUT/'stage3-commit-recovery-billing.json'


async def main():
    assert metadata.version('modal')=='1.7.0'
    assert datetime.now(timezone.utc)>=datetime(2026,12,16,7,tzinfo=timezone.utc),'WAIT_FOR_CLOSED_HOUR'
    assert not EVIDENCE.exists(),'EVIDENCE_ALREADY_EXISTS_DO_NOT_OVERWRITE'
    with CLAIM.open('x') as f:
        f.write('One read-only query for the final Stage 3 commit-recovery execution hour. Do not rerun after any outcome.\n');f.flush()
    from modal.client import _Client
    from modal_proto import api_pb2
    from google.protobuf.json_format import MessageToDict
    q=api_pb2.WorkspaceBillingReportRequest(resolution='h')
    q.start_timestamp.FromDatetime(datetime(2026,12,16,6,tzinfo=timezone.utc))
    q.end_timestamp.FromDatetime(datetime(2026,12,16,7,tzinfo=timezone.utc))
    value=dict(schema='longcat.stage3.commit-recovery-billing.v1',app_id=APP,read_only=True,
        automatic_retries=0,query_count=0,query_attempted=False,
        api_retry_parameter_supported=False,retry_policy='SINGLE_CALL_NO_MANUAL_RETRY_LOOP',
        request=MessageToDict(q,preserving_proto_field_name=True),invoice_settlement='UNVERIFIED')
    try:
        client=await _Client.from_env()
        async def collect():
            return [MessageToDict(x,preserving_proto_field_name=True)
                    async for x in client._stub.WorkspaceBillingReport.unary_stream(q)]
        value['query_attempted']=True;value['query_count']=1
        rows=await asyncio.wait_for(collect(),25)
        owned=[x for x in rows if x.get('object_id')==APP]
        value.update(query_ok=True,workspace_rows=rows,attempt_rows=owned,
            provider_reported_attempt_gross_usd=str(sum((Decimal(x['cost']) for x in owned),Decimal(0))),
            status='PROVIDER_REPORTED_CLOSED_HOUR' if owned else 'NO_USAGE_ROW_REPORTED_NOT_PROOF_OF_ZERO')
    except Exception as error:
        value.update(query_ok=False,error_type=type(error).__name__,status='UNVERIFIED_NO_RETRY')
    value['observed_at_utc']=datetime.now(timezone.utc).isoformat()
    with EVIDENCE.open('x',encoding='utf-8') as f:
        f.write(json.dumps(value,indent=2)+'\n')
    print(json.dumps(value,indent=2))


if __name__=='__main__':asyncio.run(main())
