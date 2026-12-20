"""Sealed scope for the one-attempt two-H200 benchmark."""

SCHEMA = 'longcat.stage5.cp2.v1'
CAP = '6.00'
PROFILE = dict(gpu='H200', gpu_count=2, cpu=4, ram_mib=262144,
               startup_s=120, server_s=1550, deadline_s=1520, child_s=1370,
               cleanup_s=30, status_s=30, billing_s=20)
SCOPE = dict(generate=True, rebuild=False, download=False, volume_write=False,
             volume_commit=False, one_attempt=True, automatic_retries=0,
             production_approval=False)
PARALLEL = dict(ranks=2, process_group='nccl', rendezvous='job_local_file',
                vae_decode='rank0_full_frame_broadcast', audio='rank0_original_dtype_broadcast',
                model_seed_rank0=42, native_geometry=[736, 1248])
CRITERIA = dict(min_denoising_speedup=1.4, max_controller_time_ratio=0.80,
                max_attributed_gross_usd='3.00', min_pooled_rgb_psnr_db=30,
                min_frame_rgb_psnr_p05_db=26, exact_encoded_audio=True,
                human_equivalence_required=True)
