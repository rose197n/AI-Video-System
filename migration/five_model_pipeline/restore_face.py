"""Publisher 1x full-scene restoration split immediately after the CPU DWPose track."""
import logging
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
from livevsr import media, scene
from livevsr.crop import crop_frame, detect_cuts, shot_local_boxes


def frames(movie,folder,ffmpeg):
    folder.mkdir()
    subprocess.run([ffmpeg,'-nostdin','-v','error','-i',movie,'-map','0:v:0','-vsync','0',
                    '-threads','2',folder/'%08d.png'],check=True)
    files=sorted(folder.glob('*.png'))
    if len(files)!=375:
        raise ValueError('frame alignment')
    return files


def pose(root,ffmpeg):
    import tempfile
    source = root/'musetalk.mp4'
    import hashlib
    import json
    with source.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=(root/'musetalk.validated').read_text():
        raise ValueError('Pose requires the verified MuseTalk output')
    # The inputs are already 25 FPS. Native-frame indices are identical to the publisher mapping.
    with tempfile.TemporaryDirectory(dir='/var/tmp') as d:
        paths=frames(source,Path(d)/'frames',ffmpeg)
        first=scene.rgb(paths[0])
        track=root/'dwpose.npy'
        if track.exists():
            raise FileExistsError(track)
        subprocess.run([Path.cwd().parent/'pose-venv/bin/python','-B','livevsr/pose.py','--frames',
                        paths[0].parent,'--model-dir','models/dwpose','--device','cpu','--output',track],check=True)
        actual=np.load(track,allow_pickle=False)
        if actual.shape!=(375,1,134,3) or not np.isfinite(actual).all():
            raise ValueError('incomplete DWPose track')
        cuts=detect_cuts(scene.rgb(p) for p in paths)
        boxes=shot_local_boxes(actual,first.shape[1],first.shape[0],cuts,adaptive=True)
        np.save(root/'boxes.npy',boxes,allow_pickle=False)
        Image.fromarray(crop_frame(first,boxes[0])).save(root/'face.png')
        (root/'pose-source.sha256').write_text(digest)
        print('Pose ready',len(boxes),'frames and 512x512 reference, cuts',cuts)


def restore():
    import torch
    from livevsr.pipeline import LiveVSR
    logging.basicConfig(level=logging.INFO)
    torch.cuda.set_device(0)
    if not torch.cuda.is_bf16_supported():
        raise ValueError('BF16 is required')
    torch.set_num_threads(2)
    torch.manual_seed(42)
    work=Path('/tmp/eval')
    paths=frames(work/'input.mp4',work/'frames','ffmpeg')
    boxes=np.load(work/'boxes.npy',allow_pickle=False)
    if boxes.shape!=(375,4):
        raise ValueError('wrong number of crops')
    crops=[]
    (work/'crops').mkdir()
    for path,box in zip(paths,boxes):
        target=work/'crops'/path.name
        Image.fromarray(crop_frame(scene.rgb(path),box)).save(target,compress_level=1)
        crops.append(target)
    ref=scene.rgb(work/'face.png')
    if ref.shape!=(512,512,3) or not np.array_equal(ref,scene.rgb(crops[0])):
        raise ValueError('reference geometry mismatch')
    # Same 16 kHz S16 conversion as media.prepare_audio, with exact known WAV length.
    audio=work/'audio.wav'
    subprocess.run(['ffmpeg','-nostdin','-v','error','-i',work/'speech.wav','-map','0:a:0',
                    '-af','apad','-t','15.0','-ac','1','-ar','16000','-c:a','pcm_s16le',audio], check=True)
    import wave
    with wave.open(str(audio),'rb') as wav:
        pcm=np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2').reshape(375,640)
    root=Path('models').resolve()
    model=LiveVSR(root/'TaoMate-FVSR.safetensors',root/'Wan2.2_VAE.pth',root/'hubert',
                  device='cuda:0',offload=True)
    result=model.restore(crops,ref,pcm,work,size=512,seed=42,steps=10,
                         noise=.8,shift=5.,audio_cfg=4.,ref_cfg=1.7)
    del model
    torch.cuda.empty_cache()
    composite=scene.composite(paths,crops,result,boxes,Path('livevsr/assets/paste_face_mask.png'))
    media.encode_video(composite,audio,work/'output.mp4',size=(736,1248),count=375)


if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='pose':
        pose(Path(sys.argv[2]),sys.argv[3])
    else:
        restore()
