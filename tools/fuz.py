"""Unpack a Bethesda .fuz (FUZE header + lip data + xWMA) and decode the audio to wav."""
import struct, subprocess, sys, os
def fuz_to_wav(src, dst):
    b = open(src, 'rb').read()
    assert b[:4] == b'FUZE', src
    lip = struct.unpack_from('<I', b, 8)[0]
    xwm = b[12 + lip:]
    tmp = dst + '.xwm'; open(tmp, 'wb').write(xwm)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-ac', '1', '-ar', '44100', dst], check=True)
    os.remove(tmp)
if __name__ == '__main__':
    fuz_to_wav(sys.argv[1], sys.argv[2])
