"""Pinned official loading sequence through pipe.to(0), never inference.

No runtime, Torch, CUDA or model imports occur until run() is explicitly called.
The injected component helper permits CPU-only control-flow tests.
"""
import contextlib
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import resource
import tempfile
import threading
import time
from types import SimpleNamespace


def require(ok,code):
    if not ok:raise ValueError(code)


def scope(plan):
    require(plan['scope']==dict(gpu=True,model_loading=True,generation=False,rebuild=False,
        download=False,volume_write=False,volume_commit=False),'LOAD_ONLY_SCOPE_REQUIRED')
    b=plan['baseline']
    for k,v in dict(model_type='avatar-v1.6',precision='bf16',attention='fa2',quantization=False,
        compile_dit=False,compile_vae=False,steps=8,mix_steps=4,mix_alpha=1.0).items():
        require(b.get(k)==v,'LOCKED_QUALITY_CHANGED')


def imports():
    import torch
    import torch.distributed as dist
    from transformers import AutoTokenizer, UMT5EncoderModel
    from longcat_video.pipeline_longcat_video_avatar import LongCatVideoAvatarPipeline
    from longcat_video.modules.scheduling_flow_match_euler_discrete import FlowMatchEulerDiscreteScheduler
    from longcat_video.modules.autoencoder_kl_wan import AutoencoderKLWan
    from longcat_video.modules.avatar.longcat_video_dit_avatar import LongCatVideoAvatarTransformer3DModel
    from longcat_video.context_parallel import context_parallel_util
    from longcat_video.audio_process import get_audio_encoder, get_audio_feature_extractor
    from audio_separator.separator import Separator
    return SimpleNamespace(**locals())


def quality(rt,parts):
    dit=parts['dit'];pipe=parts['pipeline']
    for k in ['text_encoder','vae','dit']:
        require(next(parts[k].parameters()).dtype==rt.torch.bfloat16,'BF16_LOAD_REQUIRED')
    require(len(dit.blocks)>0,'ATTENTION_BLOCKS_REQUIRED')
    for block in dit.blocks:
        for name in ['attn','cross_attn','audio_cross_attn']:
            attn=getattr(block,name,None)
            require(attn is not None,'ATTENTION_MODULE_REQUIRED')
            require(attn.enable_flashattn2 is True and attn.enable_flashattn3 is False and
                    attn.enable_xformers is False and not getattr(attn,'enable_bsa',False),'FA2_BASELINE_REQUIRED')
    require(dit.lora_mix_config==dict(dmd_key='dmd',opsd_key='opsd',mix_alpha=1.0,mix_steps=4),'LORA_MIX_REQUIRED')
    for key,mult,enabled in [('dmd',1.0,True),('opsd',0.0,False)]:
        loras=dit.lora_dict[key].loras
        require(bool(loras) and all(x.multiplier==mult and x.use_lora is enabled for x in loras),'LORA_STEP_ZERO_REQUIRED')
    require(pipe.model_type=='avatar-v1.5' and pipe.use_vcond is False and
            pipe._num_distill_sample_steps==8,'EIGHT_STEP_PIPELINE_REQUIRED')


def load_components(rt,checkpoint):
    """Same order, dtypes and arguments as pinned runner lines 100–204."""
    parts={};seconds={};shared=os.path.join(checkpoint,'..','LongCat-Video')
    def timed(name,action):
        begin=time.monotonic();value=action();rt.torch.cuda.synchronize()
        parts[name]=value;seconds[name]=time.monotonic()-begin
        return value
    kw=dict(torch_dtype=rt.torch.bfloat16)
    timed('tokenizer',lambda:rt.AutoTokenizer.from_pretrained(shared,subfolder='tokenizer',**kw))
    timed('text_encoder',lambda:rt.UMT5EncoderModel.from_pretrained(shared,subfolder='text_encoder',**kw))
    timed('vae',lambda:rt.AutoencoderKLWan.from_pretrained(shared,subfolder='vae',**kw))
    timed('scheduler',lambda:rt.FlowMatchEulerDiscreteScheduler.from_pretrained(checkpoint,subfolder='scheduler',**kw))
    split=rt.context_parallel_util.get_optimal_split(rt.context_parallel_util.get_cp_size())
    require(list(split)==[1,1],'SINGLE_RANK_SPLIT_REQUIRED')
    dit=timed('dit',lambda:rt.LongCatVideoAvatarTransformer3DModel.from_pretrained(
        checkpoint,subfolder='base_model',cp_split_hw=split,**kw).to(0))
    def loras():
        paths=[os.path.join(checkpoint,n,'lora.safetensors') for n in ['loraA','loraB']]
        require(all(os.path.isfile(p) for p in paths),'BOTH_ORIGINAL_LORAS_REQUIRED')
        for path,key in zip(paths,['dmd','opsd']):
            dit.load_lora(path,key,multiplier=1.0,lora_network_dim=128,lora_network_alpha=64)
        dit.enable_lora_mix('dmd','opsd',1.0,4)
    timed('loras',loras)
    audio=os.path.join(checkpoint,'whisper-large-v3')
    timed('audio_encoder',lambda:rt.get_audio_encoder(audio,'avatar-v1.5').to(0))
    timed('audio_feature_extractor',lambda:rt.get_audio_feature_extractor(audio,'avatar-v1.5'))
    def mdx():
        Path('audio_temp_file').mkdir(exist_ok=True)
        separator=rt.Separator(output_dir=Path('./audio_temp_file')/'vocals',output_single_stem='vocals',
                               model_file_dir=os.path.join(checkpoint,'vocal_separator'))
        if separator.onnx_execution_provider==['CUDAExecutionProvider']:
            separator.onnx_execution_provider=[('CUDAExecutionProvider',dict(device_id=0,cudnn_conv_algo_search='HEURISTIC'))]
        separator.load_model('Kim_Vocal_2.onnx')
        return separator
    timed('mdx',mdx)
    def pipeline():
        pipe=rt.LongCatVideoAvatarPipeline(**{k:parts[k] for k in ['tokenizer','text_encoder','vae','scheduler','dit','audio_encoder','audio_feature_extractor']},model_type='avatar-v1.5')
        pipe.to(0);return pipe
    timed('pipeline',pipeline)
    quality(rt,parts)
    return parts,seconds


class Metrics:
    """Sampled NVML peak and kernel cgroup peak; neither predicts inference peak."""
    def __init__(self,nvml,handle):
        self.nvml,self.handle=nvml,handle;self.peak=0;self.error=False
        self.done=threading.Event();self.thread=threading.Thread(target=self.poll,daemon=True)
    def poll(self):
        while not self.done.is_set():
            try:self.peak=max(self.peak,self.nvml.nvmlDeviceGetMemoryInfo(self.handle).used)
            except Exception:self.error=True
            self.done.wait(0.05)
    def __enter__(self):self.thread.start();return self
    def __exit__(self,*args):self.done.set();self.thread.join(timeout=2)


def cgroup_peak():
    for p in ['/sys/fs/cgroup/memory.peak','/sys/fs/cgroup/memory/memory.max_usage_in_bytes']:
        try:return int(Path(p).read_text().strip())
        except (OSError,ValueError):pass
    return None


def run(plan,manifest_path='/opt/step3c4/models.json',root='/models'):
    scope(plan)
    for k in ['HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY','PYTHONDONTWRITEBYTECODE']:os.environ[k]='1'
    raw=Path(manifest_path).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==plan['manifest_sha256'],'MODEL_MANIFEST_CHANGED')
    from preflight.step3c4.models import manifest
    from .verifier import verify
    start=time.monotonic();verification=verify(root,manifest(manifest_path));hash_s=time.monotonic()-start
    require(verification==dict(schema='longcat.models.v1',verified=True,files=40,bytes=plan['bytes'],
        manifest_fingerprint=plan['manifest_fingerprint']),'ALL_ORIGINAL_FILES_REQUIRED')
    rt=imports();torch=rt.torch;dist=rt.dist
    import pynvml
    import psutil
    require(torch.cuda.device_count()==1,'ONE_GPU_REQUIRED')
    gpu_name=torch.cuda.get_device_name(0);require('H200' in gpu_name,'H200_REQUIRED')
    os.environ.update(MASTER_ADDR='127.0.0.1',MASTER_PORT='29500',RANK='0',WORLD_SIZE='1',LOCAL_RANK='0')
    torch.cuda.set_device(0);torch.cuda.reset_peak_memory_stats(0)
    pynvml.nvmlInit();old_cwd=os.getcwd()
    try:
        require(pynvml.nvmlDeviceGetCount()==1,'ONE_NVML_GPU_REQUIRED')
        handle=pynvml.nvmlDeviceGetHandleByIndex(0)
        with tempfile.TemporaryDirectory(prefix='longcat-stage4-load-') as work, Metrics(pynvml,handle) as metrics:
            os.chdir(work)
            dist.init_process_group(backend='nccl',timeout=timedelta(seconds=3600*24))
            require(dist.get_rank()==0 and dist.get_world_size()==1,'SINGLE_RANK_REQUIRED')
            rt.context_parallel_util.init_context_parallel(context_parallel_size=1,global_rank=0,world_size=1)
            parts,timings=load_components(rt,os.path.join(root,'models','LongCat-Video-Avatar-1.6'))
            torch.cuda.synchronize();free,total=torch.cuda.mem_get_info(0)
            result=dict(loaded=True,quality_checks=True,generation_executed=False,baseline=plan['baseline'],
                verification=verification,hash_verification_seconds=hash_s,component_seconds=timings,
                gpu_name=gpu_name,gpu_count=1,vram_free_bytes=free,vram_total_bytes=total,
                torch_peak_allocated_bytes=torch.cuda.max_memory_allocated(0),
                torch_peak_reserved_bytes=torch.cuda.max_memory_reserved(0),nvml_sampled_peak_bytes=metrics.peak,
                nvml_sample_error=metrics.error,host_process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                host_rss_bytes=psutil.Process().memory_info().rss,cgroup_peak_bytes=cgroup_peak(),
                ephemeral_cwd_used=True,engineering_margin_pass=free>=10*1024**3,
                inference_memory_verified=False)
            require(not metrics.error,'NVML_METRICS_FAILED')
            return result
    finally:
        os.chdir(old_cwd)
        try:
            if dist.is_initialized():dist.destroy_process_group()
        finally:pynvml.nvmlShutdown()


if __name__=='__main__':
    import sys
    print(json.dumps(run(json.loads(Path(sys.argv[1]).read_text())),allow_nan=False))
