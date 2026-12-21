r"""Repack the private Greenline build in this folder with Valve's x64 BSPZIP.

From Greenline run .\kit\python-portable\python.exe -B packsize\pack.py
The build, game and deployed map remain untouched. Re-run after rebuilding.
"""
import argparse
from hashlib import file_digest, sha256
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'kit'))
from source_map import TF, VMap, u32

SOURCE = ROOT / 'build' / 'cp_process_f12.bsp'
OUTPUT = HERE / SOURCE.name
BSPZIP = TF / 'bin' / 'x64' / 'bspzip.exe'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def game_flags(v):
    # Valve may add a null terminator and change offset and compression bits.
    b = v.lumps[35]
    for i in range(u32(b)):
        tag, flags, version, offset, size = struct.unpack_from('<4sHHII', b, 4 + 16 * i)
        if tag != b'\0' * 4:
            yield (tag, flags & ~1, version, size)


def members(v):
    files = {z.filename: z for z in v.zip.infolist()}
    require(len(files) == len(v.zip.infolist()), 'Duplicate asset names')
    return files


def compare(original, packed):
    require(original.raw[:8] == packed.raw[:8] and original.raw[1032:1036] == packed.raw[1032:1036],
            'BSP type, version or revision changed')
    for i in range(64):
        require(original.info[i][2] == packed.info[i][2], f'Lump {i} version changed')
        if i not in (35, 40):
            require(original.lumps[i] == packed.lumps[i], f'Lump {i} payload changed')
    require(list(game_flags(original)) == list(game_flags(packed)), 'Game section metadata changed')
    require(original.gl == packed.gl, 'Game section tag, version, order or payload changed')
    old, new = members(original), members(packed)
    require(list(old) == list(new), 'Asset paths or order changed')
    for name in old:
        require(original.zip.read(old[name]) == packed.zip.read(new[name]), f'Asset changed: {name}')
    print(f'Byte matches for 62 regular lumps, {len(original.gl)} game sections and {len(old)} assets.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    build = parser.add_mutually_exclusive_group()
    build.add_argument('--mid', action='store_true', help='Validate Process mid plus both last points')
    build.add_argument('--passages', action='store_true', help='Pack and check the separate corridor build')
    build.add_argument('--second', action='store_true', help='Pack and check both second yards')
    args = parser.parse_args()
    source, output = SOURCE, OUTPUT
    check = ROOT / ('mid/verify.py' if args.mid else 'validation/check.py')
    if args.passages or args.second:
        area = 'second' if args.second else 'passages'
        source = ROOT / 'build' / area / SOURCE.name
        output = source.parent / 'packed' / SOURCE.name
        check = ROOT / area / 'verify.py'
    pack(source, output, check)


def pack(source, output, check):
    """Run the same byte checks for a staged iteration and the normal build."""
    require(source.resolve() != output.resolve(), 'Specify a separate packed destination')
    output.parent.mkdir(exist_ok=True, parents=True)
    if not BSPZIP.is_file():
        raise FileNotFoundError(f'Check PROCESS_TF_HOME. Missing {BSPZIP}')
    original = VMap(source)
    require('materials/greenline/gl_floor.vtf' in original.zip.namelist(), 'Expected a Greenline build')
    digest = sha256(original.raw).hexdigest()
    print('Input SHA-256', digest, flush=True)
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(dir=output.parent) as private:
        path = Path(private) / source.name
        path.write_bytes(original.raw)
        subprocess.run([str(BSPZIP), '-repack', '-compress', path.name], cwd=private,
                       env=dict(os.environ, VPROJECT=str(ROOT / 'config' / 'tf')), check=True)
        packed = VMap(path)
        require(len(packed.raw) < len(original.raw), 'No space saved')
        compare(original, packed)
        subprocess.run([sys.executable, '-B', str(check), str(path)],
                       cwd=HERE, check=True)
        with source.open('rb') as current:
            require(file_digest(current, 'sha256').hexdigest() == digest,
                    'Build changed while compressing. Run again.')
        # A renamed Windows temp file retains the temporary directory's private
        # permissions. Stage a fresh copy in the same folder as the final map.
        staged = output.with_suffix('.partial')
        require(not staged.exists(), 'Another staged map exists')
        shutil.copyfile(path, staged)
        with staged.open('rb') as current:
            require(file_digest(current, 'sha256').digest() == sha256(packed.raw).digest(),
                    'Staging copy changed')
        staged.replace(output)
    print(f'{len(original.raw):,} to {len(packed.raw):,} bytes in {time.perf_counter()-start:.1f}s.')
    print('Output', output)


if __name__ == '__main__':
    main()
