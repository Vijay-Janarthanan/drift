"""The current macOS Now Playing session. All calls run on Drift's media worker.

MediaRemote is private and some system versions don't expose a session to
third-party apps. Keep this optional so the AppleScript players still work.
"""
import ctypes as c
from datetime import datetime, timezone
from functools import cache
import math
import threading
import time

import Foundation
import objc
from playhead import Playhead


COMMANDS = {'resume': 0, 'pause': 1, 'play': 2, 'next': 4, 'previous': 5}
SEEK = 24
cosmotune_clock = Playhead()


@cache
def core_audio():
    read = c.CDLL('/System/Library/Frameworks/CoreAudio.framework/CoreAudio').AudioObjectGetPropertyData
    read.argtypes = [c.c_uint32, c.c_void_p, c.c_uint32, c.c_void_p, c.POINTER(c.c_uint32), c.c_void_p]
    read.restype = c.c_int32
    return read


def audio_output(pid):
    """Check the player's output flag without capturing audio. Older Macs may lack process properties."""
    def property_value(obj, selector, qualifier=None):
        address = (c.c_uint32 * 3)(int.from_bytes(selector, 'big'), int.from_bytes(b'glob', 'big'), 0)
        value = c.c_uint32()
        size = c.c_uint32(c.sizeof(value))
        length = c.sizeof(qualifier) if qualifier is not None else 0
        if not core_audio()(obj, address, length, c.byref(qualifier) if length else None, c.byref(size), c.byref(value)):
            return value.value

    try:
        # TranslatePIDToProcessObject on the system object, then IsRunningOutput.
        process = property_value(1, b'id2p', c.c_int32(pid))
        if process:
            active = property_value(process, b'piro')
            if active is not None:
                return bool(active)
    except (OSError, AttributeError):
        return None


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


def now_playing():
    try:
        with objc.autorelease_pool():
            path = player_path()
            if not path or not path.client():
                return
            client = path.client()
            bundle = str(client.bundleIdentifier() or '')
            request = Foundation.NSClassFromString('MRNowPlayingRequest')
            item = request.localNowPlayingItem()
            if not bundle or not item:
                return
            info = item.nowPlayingInfo() or {}
            def get(key):
                return info.get('kMRMediaRemoteNowPlayingInfo' + key)

            title, artist = str(get('Title') or ''), str(get('Artist') or '')
            playing = bool(request.localIsPlaying())
            if not playing and not (title or artist):
                return
            duration, pos = seconds(get('Duration')), seconds(get('ElapsedTime'))
            stamp = get('Timestamp')
            timestamp = stamp.timeIntervalSince1970() if hasattr(stamp, 'timeIntervalSince1970') else None
            active = audio_output(client.processIdentifier()) if bundle == 'com.cosmotune.app' else None
            if active is not None:
                # Cosmotune can leave both the Now Playing state and rate at paused
                # while output runs. An unchanged timestamp must not count time spent paused.
                playing = active
                told = datetime.fromtimestamp(timestamp, timezone.utc) if timestamp else None
                pos = cosmotune_clock.read((title, artist), pos, told, playing, duration, seconds(get('PlaybackRate')) or 1.)
            elif playing and timestamp:
                age = time.time() - timestamp
                if 0 < age <= (duration or 21600):
                    pos += age * (seconds(get('PlaybackRate')) or 1.)
            app = str(client.displayName() or bundle)
            track = dict(source=bundle, app=app, bundle=bundle, title=title, artist=artist,
                         playing=playing, duration=duration, pos=min(pos, duration) if duration else pos, seek=False)
            if duration and hasattr(request, 'localSupportedCommands'):
                track['seek'] = any(c.command() == SEEK and c.isEnabled() for c in request.localSupportedCommands() or ())
            if get('ArtworkIdentifier'):
                try:
                    track['art'] = artwork(request, path, (bundle, title, artist, str(get('ArtworkIdentifier'))))
                except Exception:
                    pass  # Artwork can be unavailable even when the track is readable.
            return track
    except (AttributeError, TypeError, ValueError, objc.error):
        return None


@cache
def controls():
    functions = {}
    objc.loadBundleFunctions(framework(), functions, [('MRMediaRemoteSendCommand', b'Bi@'),
                                                       ('MRMediaRemoteSetElapsedTime', b'vd')])
    return functions


def remote_command(bundle, action, value):
    # Commands target the system's current player. Never send one to a replacement.
    path = player_path()
    if not path or not path.client() or path.client().bundleIdentifier() != bundle:
        raise RuntimeError('Player changed')
    if action == 'seek':
        controls()['MRMediaRemoteSetElapsedTime'](seconds(value))
    elif not controls()['MRMediaRemoteSendCommand'](COMMANDS[action], None):
        raise RuntimeError('Control unavailable')
