"""Load and validate the versioned build-time integrity target manifest."""
import json
import pathlib
import re

DEFAULT_MANIFEST = pathlib.Path(__file__).with_name('reference-manifest-v1.json')


def load_manifest(path=DEFAULT_MANIFEST):
    data = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('schemaVersion') != 1:
        raise ValueError('Expected reference manifest schemaVersion 1')
    if set(data) != {'schemaVersion', 'target', 'function', 'segments', 'got'}:
        raise ValueError('Unknown or missing top-level manifest fields')

    target = data['target']
    function = data['function']
    segments = data['segments']
    got = data['got']
    if set(target) != {'library', 'abi'}:
        raise ValueError('target requires exactly library and abi')
    if target['abi'] != 'arm64-v8a':
        raise ValueError('This generator version supports arm64-v8a only')
    if not isinstance(target['library'], str) or not re.fullmatch(r'lib[A-Za-z0-9_.+-]+\.so', target['library']):
        raise ValueError('target.library must be a shared-library basename')
    if set(function) != {'symbol', 'maxSizeBytes'}:
        raise ValueError('function requires exactly symbol and maxSizeBytes')
    if not isinstance(function['symbol'], str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', function['symbol']):
        raise ValueError('function.symbol must be a C symbol name')
    if type(function['maxSizeBytes']) is not int or not 1 <= function['maxSizeBytes'] <= 65536:
        raise ValueError('function.maxSizeBytes must be between 1 and 65536')
    if set(segments) != {'selector', 'maxCount', 'maxSizeBytes'} or segments['selector'] != 'all_file_backed_executable':
        raise ValueError('Unsupported segments policy')
    if type(segments['maxCount']) is not int or not 1 <= segments['maxCount'] <= 8:
        raise ValueError('segments.maxCount must be between 1 and 8')
    if type(segments['maxSizeBytes']) is not int or not 1 <= segments['maxSizeBytes'] <= 16777216:
        raise ValueError('segments.maxSizeBytes must be between 1 and 16777216')
    if set(got) != {'symbols', 'relocationType', 'provider', 'requireZeroAddend'}:
        raise ValueError('got requires exactly symbols, relocationType, provider, requireZeroAddend')
    if (not isinstance(got['symbols'], list) or not got['symbols'] or
            any(not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name)
                for name in got['symbols']) or len(set(got['symbols'])) != len(got['symbols'])):
        raise ValueError('got.symbols must be a non-empty unique list of C symbol names')
    if type(got['relocationType']) is not int or got['relocationType'] != 1026:
        raise ValueError('Only AArch64 JUMP_SLOT relocation type 1026 is supported')
    if not isinstance(got['provider'], str) or not re.fullmatch(r'lib[A-Za-z0-9_.+-]+\.so', got['provider']):
        raise ValueError('got.provider must be a shared-library basename')
    if got['requireZeroAddend'] is not True:
        raise ValueError('This generator version requires a zero addend')
    return data
