"""Apply the pinned MuseTalk inference CLI with strict per-frame face alignment."""

import runpy
import sys
from pathlib import Path


def require_complete_track(track, frames, placeholder):
    if len(track) != 375 or len(frames) != 375:
        raise ValueError('MUSETALK_EXPECTS_375_MATCHED_INPUT_FRAMES')
    for index, box in enumerate(track):
        if tuple(box) == tuple(placeholder) or len(box) != 4 or not (box[0] < box[2] and box[1] < box[3]):
            raise ValueError(f'MUSETALK_INVALID_FACE_BBOX_AT_FRAME_{index}')
    return track, frames


def main():
    sys.path.insert(0, str(Path.cwd()))
    from musetalk.utils import preprocessing

    detect = preprocessing.get_landmark_and_bbox

    def complete_track(*args, **kwargs):
        track, frames = detect(*args, **kwargs)
        # Upstream omits latents on missed detections and later wraps their indices.
        return require_complete_track(track, frames, preprocessing.coord_placeholder)

    preprocessing.get_landmark_and_bbox = complete_track
    try:
        runpy.run_module('scripts.inference', run_name='__main__', alter_sys=True)
    finally:
        preprocessing.get_landmark_and_bbox = detect


if __name__ == '__main__':
    main()
