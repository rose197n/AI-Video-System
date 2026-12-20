"""Offline, read-only A/B comparison. Creative equivalence needs human review."""

import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path

from . import core
from .media import inspect_video, sha_file
from .policy import CAP, CRITERIA, SCHEMA


def compare_rgb(reference, candidate):
    """Compare corresponding decoded RGB frames with bounded memory."""
    import numpy as np

    def psnr(mse):
        return None if mse == 0 else 10*math.log10(255**2/mse)

    errors = []
    for first, second in zip(reference,candidate,strict=True):
        if first.shape!=second.shape or first.dtype!=np.uint8 or second.dtype!=np.uint8:
            raise ValueError('AB_FRAME_FORMAT_MISMATCH')
        difference = first.astype(np.float32)-second
        errors.append(float(np.mean(np.square(difference),dtype=np.float64)))
    if not errors:
        raise ValueError('AB_EMPTY_VIDEO')
    frame_error_p95 = float(np.quantile(errors,0.95))
    pooled_error = math.fsum(errors)/len(errors)
    return dict(frames=len(errors),identical_rgb=not any(errors),
                pooled_rgb_psnr_db=psnr(pooled_error),frame_rgb_psnr_p05_db=psnr(frame_error_p95),
                rgb_screen_pass=(pooled_error<=255**2/10**(CRITERIA['min_pooled_rgb_psnr_db']/10)
                    and frame_error_p95<=255**2/10**(CRITERIA['min_frame_rgb_psnr_p05_db']/10)))


def rgb_frames(path):
    import av

    with av.open(str(path)) as video:
        video.streams.video[0].codec_context.flags |= av.codec.context.Flags.UNALIGNED
        for frame in video.decode(video=0):
            yield frame.to_ndarray(format='rgb24')


def audio_fingerprint(path):
    import av

    digest = hashlib.sha256()
    with av.open(str(path)) as video:
        for packet in video.demux(audio=0):
            if packet.size:
                digest.update(f'{packet.pts}:{packet.duration}:{packet.time_base}:{packet.size}\n'.encode())
                digest.update(bytes(packet))
    return digest.hexdigest()


def evaluate(directory, termination_path, billing_path):
    plan = core.read(directory/'plan.json')
    reference, _ = core.make_plan()
    reference_body = {k:v for k,v in reference.items() if k not in ('operator_inputs','fingerprint')}
    candidate_body = {k:v for k,v in plan.items() if k not in ('operator_inputs','fingerprint')}
    a_plan = core.read(core.A_DIR/'plan.json')
    if (candidate_body!=reference_body or plan.get('schema')!=SCHEMA
        or core.sealed({k:v for k,v in plan.items() if k!='fingerprint'})!=plan
        or plan.get('operator_inputs')!=a_plan['operator_inputs']):
        raise ValueError('AB_PLAN_MISMATCH')
    receipt = core.read(directory/'video/receipt.json')
    result = core.read(directory/'result.json')
    resource = core.read(directory/'resource.json')
    termination = core.read(termination_path)
    billing = core.read(billing_path)
    app_id = resource['app_id']
    if (receipt['plan_fingerprint']!=plan['fingerprint'] or result['execution']!='COMPLETED'
        or result['video']!='RETRIEVED_AND_VALIDATED' or not app_id
        or termination['app_id']!=app_id or termination['termination']!='STOPPED'
        or billing['app_id']!=app_id or not billing.get('rows')
        or any(row.get('object_id')!=app_id or row.get('environment_name')!=plan['environment']
               for row in billing['rows'])):
        raise ValueError('AB_RUN_OR_PROVIDER_EVIDENCE_INCOMPLETE')
    provider = termination['provider']
    task = provider['terminal_tasks'][receipt['task_id']]
    if (provider['active_tasks'] or provider['environment']!=[dict(containers=0,gpus=0)]
        or provider['lifecycle']['lifecycle']['app_state']!='APP_STATE_STOPPED'
        or task['app_id']!=app_id or task['info']['gpu_config']!=dict(gpu_type='H200',count=2)
        or task['info']['result']['status']!='GENERIC_STATUS_SUCCESS'):
        raise ValueError('AB_EXACT_RESOURCE_STOP_REQUIRED')
    gross = sum((Decimal(row['cost']) for row in billing['rows']),Decimal(0))
    if not gross.is_finite() or gross<=0 or gross!=Decimal(billing['provider_reported_gross_usd']):
        raise ValueError('AB_PROVIDER_COST_INVALID')
    from .retrieve import check_manifest

    check_manifest(receipt['metrics'],plan)
    raw_paths = {name: directory/'video'/name for name in ('native.mp4','delivery.mp4')}
    for name,path in raw_paths.items():
        entry = receipt['metrics']['files'][name]
        if sha_file(path)!=entry['sha256'] or path.stat().st_size!=entry['bytes']:
            raise ValueError('AB_RETRIEVED_FILE_CHECKSUM_MISMATCH')
        inspect_video(path,delivery=name=='delivery.mp4')
    prior = core.A_DIR/'video/delivery.mp4'
    candidate = raw_paths['delivery.mp4']
    pixels = compare_rgb(rgb_frames(prior),rgb_frames(candidate))
    audio_equal = audio_fingerprint(prior)==audio_fingerprint(candidate)
    denoising = sum(s['denoising']['wall_seconds'] for s in receipt['metrics']['profile']['segments'])
    a = plan['benchmark']['metrics']
    speedup = a['denoising_seconds']/denoising if denoising > 0 else 0
    wall_ratio = result['elapsed_seconds']/a['controller_seconds']
    speed_ok = speedup>=CRITERIA['min_denoising_speedup'] and 0<wall_ratio<=CRITERIA['max_controller_time_ratio']
    cost_ok = gross<=Decimal(CRITERIA['max_attributed_gross_usd'])
    media_ok = pixels['frames']==300 and pixels['rgb_screen_pass'] and audio_equal
    return dict(control=a,candidate=dict(denoising_seconds=denoising,
                 controller_seconds=result['elapsed_seconds'],provider_gross_usd=str(gross)),
                 denoising_speedup=speedup,controller_wall_ratio=wall_ratio,
                 speed_screen_pass=speed_ok,cost_screen_pass=cost_ok,within_gross_ceiling=gross<=Decimal(CAP),
                 media_screen_pass=media_ok,encoded_audio_timeline_identical=audio_equal,
                 delivery_file_identical=sha_file(prior)==sha_file(candidate),decoded_rgb=pixels,
                 decision='HUMAN_EQUIVALENCE_REVIEW_REQUIRED' if speed_ok and cost_ok and media_ok else 'BENCHMARK_GATE_FAILED')


def check_control_media():
    core.make_plan()
    native = core.A_DIR/'video/native.mp4'
    delivery = core.A_DIR/'video/delivery.mp4'
    native_info = inspect_video(native)
    delivery_info = inspect_video(delivery,delivery=True)
    pixels = compare_rgb(rgb_frames(delivery),rgb_frames(delivery))
    same_audio = audio_fingerprint(native)==audio_fingerprint(delivery)
    if not pixels['identical_rgb'] or pixels['frames']!=300 or not same_audio:
        raise ValueError('AB_ARCHIVED_CONTROL_SELF_CHECK_FAILED')
    return dict(decision='ARCHIVED_CONTROL_CPU_MEDIA_SELF_CHECK_PASS',
                native=native_info,delivery=delivery_info,decoded_rgb=pixels,
                encoded_audio_timeline_identical=same_audio)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('attempt',type=Path,nargs='?')
    parser.add_argument('--termination',type=Path)
    parser.add_argument('--billing',type=Path)
    parser.add_argument('--check-control',action='store_true')
    args = parser.parse_args()
    comparison_arguments = (args.attempt,args.termination,args.billing)
    if args.check_control and not any(comparison_arguments):
        value = check_control_media()
    elif not args.check_control and all(comparison_arguments):
        value = evaluate(*comparison_arguments)
    else:
        parser.error('use --check-control or supply attempt, --termination and --billing')
    print(json.dumps(value,indent=2,allow_nan=False))
