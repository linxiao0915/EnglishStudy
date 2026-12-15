"""Render only the public lessons' fixed audio references into a clean staging tree."""
import json
import sys
from pathlib import Path

import av
from app.services.tts_cache_service import TTSCacheService

root = Path(sys.argv[1]).resolve()
tts = TTSCacheService(root / 'render-cache', models_dir=Path(sys.argv[2]).resolve())
for lesson in sorted((root / 'src/content/packs').glob('*/lesson.json')):
    for item in json.loads(lesson.read_text('utf-8'))['items']:
        if not item.get('audio'):
            continue
        target = (lesson.parent / item['audio']).resolve()
        assert target.is_relative_to(lesson.parent) and target.suffix == '.mp3'
        target.parent.mkdir(exist_ok=True)
        wav = root / 'sample.wav'
        text = item['tts_text']
        if not (tts._synthesize_kokoro_wav(text, wav, 'us') or tts.synthesize_offline_wav(text, wav)):
            raise RuntimeError(target)
        with av.open(str(wav)) as source, av.open(str(target), 'w') as output:
            stream = output.add_stream("libmp3lame", rate=24000)
            stream.layout = "mono"
            for frame in source.decode(audio=0):
                frame.pts = None
                output.mux(stream.encode(frame))
            output.mux(stream.encode(None))
        with av.open(str(target)) as check:
            assert sum(f.samples for f in check.decode(audio=0)) > 2400
        print(target.name, flush=True)
