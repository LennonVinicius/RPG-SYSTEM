"""Runs in the optional STT environment, never imported by the web app."""
import json
import sys
from pathlib import Path


def main():
    from faster_whisper import WhisperModel
    model, source, output = map(Path, sys.argv[1:])
    engine = WhisperModel(str(model), device='cpu', compute_type='int8', cpu_threads=4, num_workers=1, local_files_only=True)
    segments, _ = engine.transcribe(str(source), language='pt', task='transcribe', beam_size=1,
                                    condition_on_previous_text=False, vad_filter=True)
    text = ' '.join(segment.text.strip() for segment in segments).strip()
    Path(output).write_text(json.dumps({'text': text}, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
