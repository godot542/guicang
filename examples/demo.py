from pathlib import Path
import sys, tempfile, json
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'python'))
from core import Memory
with tempfile.TemporaryDirectory(prefix='guicang-demo-') as d:
    m = Memory(d, persona='companion', user='demo-user')
    try:
        original = '我很喜欢在湖边散步。'
        source = m.record(original, 'demo:message-1', speaker='user')
        episode = m.remember(original, source['source_id'], original, kind='episode', trust='user')
        reflection = m.appraise(episode['id'], '我理解这次体验可能让人放松。', perspective='self')
        print(json.dumps({'episode': episode, 'reflection': reflection, 'recall': m.experience_context('湖边散步')}, ensure_ascii=False, indent=2))
    finally:
        m.close()

