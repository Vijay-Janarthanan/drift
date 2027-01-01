"""The current macOS Now Playing session. All calls run on Drift's media worker.

MediaRemote is private. Since macOS 15.4 it takes the commands of other apps, but tells the
song only to Apple's own programs, so the song is read with osascript. It also names the
player to other apps only once and never again when another one takes over. Keep this
optional so the AppleScript players still work.
"""
import ctypes as c
from datetime import datetime, timezone
from functools import cache
import json
import math
import subprocess
import threading
import time

import Foundation
import objc
from playhead import Playhead


COMMANDS = {'resume': 0, 'pause': 1, 'play': 2, 'next': 4, 'previous': 5}
SEEK = 24
cosmotune_clock = Playhead()
kept = {}, float('-inf')


@cache
def core_audio():
    read = c.CDLL('/System/Library/Frameworks/CoreAudio.framework/CoreAudio').AudioObjectGetPropertyData
    read.argtypes = [c.c_uint32, c.c_void_p, c.c_uint32, c.c_void_p, c.POINTER(c.c_uint32), c.c_void_p]
    read.restype = c.c_int32
    return read


def audio_property(obj, selector, qualifier=None):
    address = (c.c_uint32 * 3)(int.from_bytes(selector, 'big'), int.from_bytes(b'glob', 'big'), 0)
    value = c.c_uint32()
    size = c.c_uint32(c.sizeof(value))
    length = c.sizeof(qualifier) if qualifier is not None else 0
    if not core_audio()(obj, address, length, c.byref(qualifier) if length else None, c.byref(size), c.byref(value)):
        return value.value


def audio_output(pid):
    """Check the player's output flag without capturing audio. Older Macs may lack process properties."""
    try:
        # TranslatePIDToProcessObject on the system object, then IsRunningOutput.
        process = audio_property(1, b'id2p', c.c_int32(pid))
        if process:
            active = audio_property(process, b'piro')
            if active is not None:
                return bool(active)
    except (OSError, AttributeError):
        return None


def sounding():
    """Whether any app uses the sound output now. None if the Mac doesn't tell."""
    try:
        # DefaultOutputDevice on the system object, then DeviceIsRunningSomewhere.
        device = audio_property(1, b'dOut')
        active = audio_property(device, b'gone') if device else None
        return None if active is None else bool(active)
    except (OSError, AttributeError):
        return None


@cache
def told_only_to_apple():
    version = Foundation.NSProcessInfo.processInfo().operatingSystemVersion()
    return (version.majorVersion, version.minorVersion) >= (15, 4)


@cache
def framework():
    bundle = Foundation.NSBundle.bundleWithPath_('/System/Library/PrivateFrameworks/MediaRemote.framework')
    if bundle and bundle.load():
        return bundle


def player_path():
    if framework():
        request = Foundation.NSClassFromString('MRNowPlayingRequest')
        if request and hasattr(request, 'localNowPlayingPlayerPath'):
            return request.localNowPlayingPlayerPath()


@cache
def artwork_queue():
    # The optional artwork call takes a completion block with one MRArtwork.
    objc.registerMetaDataForSelector(b'MRNowPlayingRequest', b'requestNowPlayingItemArtworkOnQueue:completion:', {
        'arguments': {3: {'callable': {'retval': {'type': b'v'},
                                      'arguments': {0: {'type': b'^v'}, 1: {'type': b'@'}}}}}})
    functions = {}
    objc.loadBundleFunctions(None, functions, [('dispatch_get_global_queue', b'@lL')])
    return functions['dispatch_get_global_queue'](0, 0)


cover = None


def artwork(request, path, key):
    global cover
    if cover and cover[0] == key:
        return cover[1]
    ready = threading.Event()
    images = []

    def receive(art):
        try:
            data = art.imageData() if art else None
            if data and len(data) <= 8000000:
                images.append(bytes(data))
        finally:
            ready.set()

    queue = artwork_queue()
    reader = request.alloc().initWithPlayerPath_(path)
    reader.requestNowPlayingItemArtworkOnQueue_completion_(queue, receive)
    if ready.wait(.3) and images:
        cover = key, images[0]
        return images[0]


def seconds(value):
    try:
        n = float(value.replace(',', '.') if isinstance(value, str) else value)
        if math.isfinite(n) and n >= 0:
            return n
    except (TypeError, ValueError, OverflowError):
        pass
    return 0.


def told_here(path, request):
    """The song as macOS before 15.4 tells it to Drift itself."""
    item = request.localNowPlayingItem()
    if not item:
        return
    client = path.client()
    info = item.nowPlayingInfo() or {}
    def get(key):
        return info.get('kMRMediaRemoteNowPlayingInfo' + key)

    stamp = get('Timestamp')
    return dict(bundle=client.bundleIdentifier(), app=client.displayName(), pid=client.processIdentifier(),
                title=get('Title'), artist=get('Artist'), duration=get('Duration'), pos=get('ElapsedTime'),
                rate=get('PlaybackRate'), cover=get('ArtworkIdentifier'), playing=request.localIsPlaying(),
                stamp=stamp.timeIntervalSince1970() if hasattr(stamp, 'timeIntervalSince1970') else None,
                seek=hasattr(request, 'localSupportedCommands') and any(
                    c.command() == SEEK and c.isEnabled() for c in request.localSupportedCommands() or ()))


# The same questions in JavaScript. It sends no Apple events, so macOS asks for no permission.
ASK = """ObjC.import('Foundation')
function run() {
  $.NSBundle.bundleWithPath('/System/Library/PrivateFrameworks/MediaRemote.framework').load
  const request = $.NSClassFromString('MRNowPlayingRequest')
  const path = request.localNowPlayingPlayerPath, item = request.localNowPlayingItem
  if (path.isNil() || item.isNil()) return '{}'
  const client = path.client, info = item.nowPlayingInfo, commands = request.localSupportedCommands
  const get = key => info.objectForKey('kMRMediaRemoteNowPlayingInfo' + key)
  const plain = key => { const value = get(key); return value.isNil() ? null : ObjC.unwrap(value) }
  const stamp = get('Timestamp')
  let seek = false
  for (let n = 0; !commands.isNil() && n < commands.count; n++) {
    const c = commands.objectAtIndex(n)
    if (c.command == SEEK && c.isEnabled) seek = true
  }
  return JSON.stringify({
    bundle: ObjC.unwrap(client.bundleIdentifier), app: ObjC.unwrap(client.displayName), pid: client.processIdentifier,
    title: plain('Title'), artist: plain('Artist'), duration: plain('Duration'), pos: plain('ElapsedTime'),
    rate: plain('PlaybackRate'), stamp: stamp.isNil() ? null : stamp.timeIntervalSince1970,
    playing: !!request.localIsPlaying, seek: seek})
}""".replace('SEEK', str(SEEK))


def told_to_apple(fresh):
    """The song as macOS tells it to osascript, which is Apple's own program."""
    global kept
    song, at = kept
    age = time.monotonic() - at
    # Each question starts a process. Without a sound on this Mac, a paused or missing song rarely changes.
    if not fresh and age < 12 and not song.get('playing') and sounding() is False:
        return song
    try:
        song = json.loads(subprocess.check_output(['/usr/bin/osascript', '-l', 'JavaScript', '-e', ASK],
                                                  timeout=3, stderr=subprocess.DEVNULL))
        song = song if isinstance(song, dict) else {}
        kept = song, time.monotonic()
    except (ValueError, OSError, subprocess.SubprocessError):
        # A busy Mac may be slow once, and the song stays. A press must not go to somebody else.
        if fresh or age > 10:
            raise
    return song


def now_playing(fresh=False):
    """The system's player and its song. fresh asks anew, for a press that must reach the right player."""
    try:
        with objc.autorelease_pool():
            here = not told_only_to_apple()
            if here:
                path = player_path()
                request = Foundation.NSClassFromString('MRNowPlayingRequest')
                song = path and path.client() and told_here(path, request)
            else:
                song = told_to_apple(fresh)
            if not song:
                return
            bundle, title, artist = (str(song.get(k) or '') for k in ('bundle', 'title', 'artist'))
            playing = bool(song['playing']) if bundle else False
            if not bundle or not playing and not (title or artist):
                return
            duration, pos, timestamp = seconds(song['duration']), seconds(song['pos']), seconds(song['stamp'])
            rate = seconds(song['rate']) or 1.
            active = audio_output(song['pid']) if bundle == 'com.cosmotune.app' else None
            if active is not None:
                # Cosmotune can leave both the Now Playing state and rate at paused
                # while output runs. An unchanged timestamp must not count time spent paused.
                playing = active
                told = datetime.fromtimestamp(timestamp, timezone.utc) if timestamp else None
                pos = cosmotune_clock.read((title, artist), pos, told, playing, duration, rate)
            elif playing and timestamp:
                age = time.time() - timestamp
                if 0 < age <= (duration or 21600):
                    pos += age * rate
            track = dict(source=bundle, app=str(song['app'] or bundle), bundle=bundle, title=title, artist=artist,
                         playing=playing, duration=duration, pos=min(pos, duration) if duration else pos,
                         seek=bool(duration and song['seek']))
            if here and song['cover']:
                try:
                    track['art'] = artwork(request, path, (bundle, title, artist, str(song['cover'])))
                except Exception:
                    pass  # Artwork can be unavailable even when the track is readable.
            return track
    except (AttributeError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError, objc.error):
        return None


@cache
def controls():
    functions = {}
    objc.loadBundleFunctions(framework(), functions, [('MRMediaRemoteSendCommand', b'Bi@'),
                                                       ('MRMediaRemoteSetElapsedTime', b'vd')])
    return functions


def remote_command(bundle, action, value):
    # Commands target the system's current player. Never send one to a replacement.
    global kept
    if told_only_to_apple():
        current = kept[0].get('bundle')   # Asked just before, see native.media.
        kept = kept[0], float('-inf')     # The song changes now, so ask again.
    else:
        path = player_path()
        current = path and path.client() and path.client().bundleIdentifier()
    if current != bundle:
        raise RuntimeError('Player changed')
    if action == 'seek':
        controls()['MRMediaRemoteSetElapsedTime'](seconds(value))
    elif not controls()['MRMediaRemoteSendCommand'](COMMANDS[action], None):
        raise RuntimeError('Control unavailable')
