"""Qwen3-TTS Base voice clone in its independently pinned local environment."""

import json
from pathlib import Path
import sys


def synthesize(request):
    import soundfile
    import torch
    from qwen_tts import Qwen3TTSModel

    checkpoint = Path(request['checkpoint']).resolve(strict=True)
    if not (checkpoint / 'config.json').is_file():
        raise ValueError('local Qwen checkpoint required')
    output = Path(request['output'])
    if output.exists():
        raise ValueError('speech output already exists')
    torch.manual_seed(42)
    model = Qwen3TTSModel.from_pretrained(str(checkpoint), local_files_only=True,
                                           device_map='cuda:0', dtype=torch.bfloat16,
                                           attn_implementation='flash_attention_2')
    waves, rate = model.generate_voice_clone(text=request['text'], language=request['language'],
                                             ref_audio=request['reference'], ref_text=request['transcript'],
                                             x_vector_only_mode=False)
    if len(waves) != 1 or rate <= 0 or len(waves[0]) == 0:
        raise ValueError('expected a single nonempty speech take')
    soundfile.write(str(output), waves[0], rate, format='WAV', subtype='PCM_24')
    return {'sample_rate': rate, 'samples': len(waves[0]), 'creative_review': 'UNREVIEWED'}


if __name__ == '__main__':
    print(json.dumps(synthesize(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))))
