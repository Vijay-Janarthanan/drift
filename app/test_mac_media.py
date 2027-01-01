"""The system player and the two scriptable players, without touching real playback."""
import json
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core import defaults
import native
import studio


@unittest.skipUnless(sys.platform == 'darwin', 'macOS playback sources')
class MacPlayers(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(native, sources=[], last='', preferred=''))
        self.running = {'com.cosmotune.app'}
        workspace = self.enterContext(patch.object(native.AppKit, 'NSWorkspace'))
        workspace.sharedWorkspace.return_value.runningApplications.side_effect = lambda: [
            SimpleNamespace(bundleIdentifier=lambda key=key: key) for key in self.running]
        self.system = self.enterContext(patch.object(native, 'now_playing'))
        self.system.return_value = dict(source='com.cosmotune.app', app='Cosmotune',
                                        bundle='com.cosmotune.app', title='River', artist='Band',
                                        playing=False, duration=185., pos=32., seek=True)
        self.script = self.enterContext(patch.object(native, 'osa', return_value=''))
        self.control = self.enterContext(patch.object(native, 'remote_command'))
        self.real_cover = native.music_cover
        self.cover = self.enterContext(patch.object(native, 'music_cover', return_value=b'cover'))

    def test_paused_system_player_is_in_the_menu_and_follows_playback(self):
        hub = SimpleNamespace(o={**defaults, **studio.extras}, track=native.media())
        view = studio.Studio(hub)
        self.assertIn('Cosmotune', [name for name, _ in view.source_choices()])
        self.assertEqual(view.song()['title'], 'River')
        self.assertFalse(view.song()['playing'])
        self.system.return_value.update(playing=True, title='Sky')
        hub.track = native.media()
        self.assertEqual(view.song()['title'], 'Sky')
        self.assertTrue(view.song()['playing'])
        self.system.return_value = None
        hub.track = native.media()
        self.assertTrue(view.song()['local'])
        self.assertNotIn('Cosmotune', [name for name, _ in view.source_choices()])

    def test_now_playing_survives_a_denied_apple_event(self):
        self.running.add('com.apple.Music')
        self.script.side_effect = subprocess.CalledProcessError(1, 'osascript')
        self.assertEqual(native.media().get('app'), 'Cosmotune')

    def test_apple_script_player_with_missing_times_is_still_available(self):
        self.running.add('com.spotify.client')
        self.system.return_value = None
        self.script.return_value = 'playing\nmissing value\nmissing value\nLive\nStation'
        track = native.media()
        self.assertEqual(track.get('title'), 'Live')
        self.assertFalse(track['seek'])

    def test_player_row_only_appears_for_multiple_players(self):
        from island import Island, sizes
        players = [{'id': 'com.cosmotune.app'}, {'id': 'Spotify'}]
        panel = SimpleNamespace(o=defaults, h=SimpleNamespace(handy=None, track={}))
        for count, extra in ((0, 0), (1, 0), (2, 40)):
            panel.h.track['players'] = players[:count]
            for name in ('Home', 'Media', 'Lyrics'):
                with self.subTest(count=count, view=name):
                    self.assertEqual(Island.wide(panel, name)[1], sizes[name][1] + extra)

    def test_two_players_switch_without_sending_an_app_name_to_applescript(self):
        self.running.add('com.spotify.client')
        self.script.return_value = 'playing\n10,5\n220000\nSecond\nBand'
        track = native.media()
        self.assertEqual((track['title'], track['pos'], track['duration']), ('Second', 10.5, 220))
        self.assertEqual([p['app'] for p in track['players']], ['Spotify', 'Cosmotune'])
        track = native.media('switch', 'com.cosmotune.app')
        self.assertEqual(track['title'], 'River')
        self.assertTrue(track['playing'])
        self.control.assert_called_once_with('com.cosmotune.app', 'resume', 0)
        self.script.assert_called_with('tell application "Spotify" to pause')

    def test_failed_switch_leaves_the_current_player_running(self):
        self.running.add('com.spotify.client')
        self.script.return_value = 'playing\n11\n220000\nSecond\nBand'
        self.control.side_effect = RuntimeError('Player changed')
        with self.assertRaises(RuntimeError):
            native.media('switch', 'com.cosmotune.app')
        self.assertEqual(native.media()['title'], 'Second')
        self.assertFalse(any('to pause' in args[0][0] for args in self.script.call_args_list))

    def switch_to_spotify(self, refuse=False):
        """Cosmotune plays as the system's player. macOS hands that place to Spotify as soon as Spotify plays."""
        self.running.add('com.spotify.client')
        self.system.return_value['playing'] = True
        playing, done = {'com.cosmotune.app'}, []
        def script(code):
            if 'player state' in code:
                return f"{'playing' if 'Spotify' in playing else 'paused'}\n11\n220000\nSecond\nBand"
            done.append('Spotify ' + code.rsplit(' ', 1)[1])
            if refuse:
                raise subprocess.CalledProcessError(1, 'osascript')
            playing.add('Spotify')
            return ''
        def command(bundle, action, value):
            if 'Spotify' in playing:
                raise RuntimeError('Player changed')
            done.append('Cosmotune ' + action)
            (playing.add if action == 'resume' else playing.discard)(bundle)
        self.script.side_effect, self.control.side_effect = script, command
        native.media()
        return playing, done

    def test_switching_away_from_the_system_player_pauses_it(self):
        playing, _ = self.switch_to_spotify()
        track = native.media('switch', 'Spotify')
        self.assertEqual(playing, {'Spotify'})
        self.assertEqual((track['title'], [p['playing'] for p in track['players']]), ('Second', [True, False]))

    def test_the_system_player_goes_on_if_the_other_refuses(self):
        playing, done = self.switch_to_spotify(refuse=True)
        with self.assertRaises(subprocess.CalledProcessError):
            native.media('switch', 'Spotify')
        self.assertEqual(playing, {'com.cosmotune.app'})
        self.assertEqual(done, ['Cosmotune pause', 'Spotify play', 'Cosmotune resume'])

    def test_a_press_asks_anew_who_plays(self):
        native.media()
        self.system.assert_called_with(False)
        native.media('next')
        self.system.assert_called_with(True)

    def test_a_seek_shows_at_once(self):
        native.media()
        self.assertEqual(native.media('seek', 90.)['pos'], 90.)

    def test_a_control_does_not_follow_a_player_change_between_polls(self):
        native.media()
        self.system.return_value = dict(self.system.return_value, app='Browser',
                                        source='example.browser', bundle='example.browser')
        track = native.media('next')
        self.control.assert_not_called()
        self.assertEqual(track['app'], 'Browser')

    def test_system_music_is_listed_only_once(self):
        self.running.add('com.apple.Music')
        self.system.return_value.update(app='Music', source='com.apple.Music', bundle='com.apple.Music')
        self.script.return_value = 'playing\n10\n180\nRiver\nBand'
        self.assertEqual([row['id'] for row in native.media()['players']], ['Music'])
        self.script.assert_not_called()

    def test_music_keeps_its_own_cover_when_macos_gives_none(self):
        self.assertNotIn('art', native.media())
        self.cover.assert_not_called()
        self.running.add('com.apple.Music')
        self.system.return_value.update(app='Music', source='com.apple.Music', bundle='com.apple.Music')
        self.assertEqual(native.media()['art'], b'cover')
        self.system.return_value['art'] = b'from macOS'
        self.assertEqual(native.media()['art'], b'from macOS')
        self.cover.assert_called_once()

    def test_music_is_asked_once_for_the_cover_of_a_song(self):
        self.script.return_value = '«data tdtaFFD8FF00»'
        for song in ('River', 'River', 'Sky'):
            self.assertEqual(self.real_cover((song, 'Band')), b'\xff\xd8\xff\x00')
        self.assertEqual(self.script.call_count, 2)
        self.script.side_effect = subprocess.CalledProcessError(1, 'osascript')     # No cover, or not allowed.
        self.assertEqual([self.real_cover(('Rain', 'Band')) for _ in range(3)], [None] * 3)
        self.assertEqual(self.script.call_count, 3)

    def test_an_unanswered_question_for_music_holds_a_song_only_once(self):
        self.script.side_effect = subprocess.TimeoutExpired('osascript', 5)
        self.assertEqual([self.real_cover(('Snow', 'Band')) for _ in range(3)], [None] * 3)
        self.script.assert_called_once()
        self.script.side_effect, self.script.return_value = None, '«data JPEGFFD8»'
        self.assertEqual(self.real_cover(('Hail', 'Band')), b'\xff\xd8')

    def test_pause_stays_pause_if_the_player_changes_state_before_the_click_arrives(self):
        from drift import Hub
        self.system.return_value['playing'] = True
        hub = SimpleNamespace(track=native.media(), job=lambda key, work: work())
        self.system.return_value = dict(self.system.return_value, playing=False)
        Hub.media(hub, 'play')
        self.control.assert_called_once_with('com.cosmotune.app', 'pause', 0)

    def test_resume_is_explicit_and_works_from_a_paused_track(self):
        from drift import Hub
        hub = SimpleNamespace(track=native.media(), job=lambda key, work: work())
        Hub.media(hub, 'play')
        self.control.assert_called_once_with('com.cosmotune.app', 'resume', 0)


@unittest.skipUnless(sys.platform == 'darwin', 'macOS Now Playing API')
class NowPlaying(unittest.TestCase):
    def setUp(self):
        import mac_media
        self.media = mac_media
        self.client = SimpleNamespace(bundleIdentifier=lambda: 'com.cosmotune.app', displayName=lambda: 'Cosmotune',
                                      processIdentifier=lambda: 1234)
        self.path = SimpleNamespace(client=lambda: self.client)
        self.output = self.enterContext(patch.object(mac_media, 'audio_output', return_value=None))
        self.enterContext(patch.object(mac_media, 'cosmotune_clock', mac_media.Playhead()))
        self.info = dict(Title='Song', Artist='Performer', Duration=120., ElapsedTime=12., PlaybackRate=1.5,
                         Timestamp=SimpleNamespace(timeIntervalSince1970=lambda: 1000.))
        item = SimpleNamespace(nowPlayingInfo=lambda: {'kMRMediaRemoteNowPlayingInfo'+k:v for k,v in self.info.items()})
        command = SimpleNamespace(command=lambda: 24, isEnabled=lambda: True)
        self.request = SimpleNamespace(localNowPlayingItem=lambda: item, localIsPlaying=lambda: True,
                                       localSupportedCommands=lambda: [command])
        self.enterContext(patch.object(mac_media, 'player_path', return_value=self.path))
        self.enterContext(patch.object(mac_media.Foundation, 'NSClassFromString', return_value=self.request))
        self.enterContext(patch.object(mac_media.time, 'time', return_value=1010.))
        self.clock = self.enterContext(patch.object(mac_media.time, 'monotonic', return_value=50.))
        self.enterContext(patch.object(mac_media, 'kept', ({}, float('-inf'))))
        self.enterContext(patch.object(mac_media, 'sounding', return_value=True))
        self.version_rule = mac_media.told_only_to_apple.__wrapped__
        self.only_apple = self.enterContext(patch.object(mac_media, 'told_only_to_apple', return_value=False))
        self.tool = self.enterContext(patch.object(mac_media.subprocess, 'check_output', return_value=b'{}'))

    def withhold(self, **said):
        """macOS 15.4 and later. Drift itself is told no song, and hears of the first player only, never of the next."""
        self.only_apple.return_value = True
        self.media.player_path.side_effect = AssertionError('this answer is out of date')
        answer = dict(bundle='com.cosmotune.app', app='Cosmotune', pid=1234, title='Söng', artist='Performer',
                      duration=120, pos=12, rate=1.5, stamp=1000, playing=True, seek=True)
        self.tool.return_value = json.dumps({**answer, **said}, ensure_ascii=False).encode()

    def test_the_version_of_this_mac_decides(self):
        self.assertIsInstance(self.version_rule(), bool)
        with patch.object(self.media.Foundation, 'NSProcessInfo') as info:
            for version, only_apple in (((14, 7, 1), False), ((15, 3, 2), False), ((15, 4, 0), True), ((26, 0, 0), True)):
                info.processInfo.return_value.operatingSystemVersion.return_value = version
                self.assertIs(self.version_rule(), only_apple, version)

    def test_withheld_song_is_read_with_apples_own_tool(self):
        self.withhold()
        track = self.media.now_playing()
        self.assertEqual((track['source'], track['app'], track['title'], track['artist']),
                         ('com.cosmotune.app', 'Cosmotune', 'Söng', 'Performer'))
        self.assertEqual((track['playing'], track['duration'], track['pos'], track['seek']), (True, 120., 27., True))
        self.assertEqual(self.tool.call_args[0][0][:3], ['/usr/bin/osascript', '-l', 'JavaScript'])
        self.assertLessEqual(self.tool.call_args[1]['timeout'], 5)

    def test_withheld_song_follows_the_sound_of_cosmotune(self):
        self.withhold(playing=False, rate=0)
        self.output.return_value = True
        track = self.media.now_playing()
        self.assertEqual((track['playing'], track['pos']), (True, 22.))
        self.output.assert_called_with(1234)

    def test_missing_values_of_a_withheld_song(self):
        self.withhold(app=None, artist=None, duration=None, pos=None, rate=None, stamp=None, seek=True)
        track = self.media.now_playing()
        self.assertEqual((track['app'], track['artist'], track['duration'], track['pos'], track['seek']),
                         ('com.cosmotune.app', '', 0., 0., False))

    def test_apples_tool_may_fail(self):
        self.withhold()
        for answer in (b'', b'{}', b'[]', b'null', b'not json', b'\xff'):
            self.tool.return_value = answer
            self.assertIsNone(self.media.now_playing(), answer)
        for error in (subprocess.TimeoutExpired('osascript', 3), subprocess.CalledProcessError(1, 'osascript'), OSError()):
            self.tool.side_effect = error
            self.assertIsNone(self.media.now_playing(), error)

    def test_one_slow_answer_does_not_lose_the_song(self):
        self.withhold()
        self.media.now_playing()
        self.tool.side_effect = subprocess.TimeoutExpired('osascript', 3)
        self.assertEqual(self.media.now_playing()['title'], 'Söng')
        self.assertIsNone(self.media.now_playing(True), 'a press needs to know who plays now')
        self.clock.return_value = 65.
        self.assertIsNone(self.media.now_playing())

    def test_commands_follow_a_change_of_player(self):
        self.withhold()
        self.media.now_playing(True)
        self.withhold(bundle='example.browser')
        self.media.now_playing(True)
        events = []
        with patch.object(self.media, 'controls', return_value=dict(
                MRMediaRemoteSendCommand=lambda code, options: events.append(code) is None)):
            self.media.remote_command('example.browser', 'pause', 0)
            with self.assertRaises(RuntimeError):
                self.media.remote_command('com.cosmotune.app', 'pause', 0)
        self.assertEqual(events, [1])

    def test_a_silent_mac_is_asked_rarely(self):
        def asked(*a):
            before = self.tool.call_count
            self.media.now_playing(*a)
            return self.tool.call_count - before
        self.withhold(playing=False)
        self.output.return_value = False
        self.assertEqual(asked(), 1)
        self.assertEqual(asked(), 1, 'something makes a sound')
        self.media.sounding.return_value = False
        self.assertEqual(asked(), 0)
        self.assertEqual(self.media.now_playing()['title'], 'Söng')
        self.assertEqual(asked(True), 1, 'a press')
        with patch.object(self.media, 'controls', return_value=dict(MRMediaRemoteSendCommand=lambda *a: True)):
            self.media.remote_command('com.cosmotune.app', 'next', 0)
        self.assertEqual(asked(), 1, 'after a press')
        self.clock.return_value += 13
        self.assertEqual(asked(), 1, 'now and then')
        self.media.sounding.return_value = None
        self.assertEqual(asked(), 1, 'nobody knows')
        self.media.sounding.return_value = False
        self.withhold(playing=True)
        self.clock.return_value += 13
        self.assertEqual([asked(), asked()], [1, 1], 'it plays somewhere else, such as on a speaker in the room')

    def test_apples_tool_is_only_started_when_it_is_needed(self):
        self.media.now_playing()
        with patch.object(self.media, 'player_path', return_value=None):
            self.media.now_playing()
        self.tool.assert_not_called()

    def test_system_position_accounts_for_rate_and_holds_when_paused(self):
        track = self.media.now_playing()
        self.assertEqual((track['app'], track['pos'], track['seek']), ('Cosmotune', 27., True))
        self.request.localIsPlaying = lambda: False
        self.assertEqual(self.media.now_playing()['pos'], 12.)

    def test_bad_times_and_unavailable_controls_keep_the_title(self):
        self.info.update(Duration=float('nan'), ElapsedTime=-1)
        self.request.localIsPlaying = lambda: False
        self.request.localSupportedCommands = lambda: None
        track = self.media.now_playing()
        self.assertEqual((track['title'], track['duration'], track['pos'], track['seek']), ('Song', 0., 0., False))

    def test_unavailable_system_session_returns_no_player(self):
        with patch.object(self.media, 'player_path', return_value=None):
            self.assertIsNone(self.media.now_playing())

    def test_cosmotune_can_be_audible_while_now_playing_reports_paused(self):
        self.request.localIsPlaying = lambda: False
        self.info['PlaybackRate'] = 0.
        self.output.return_value = True
        track = self.media.now_playing()
        self.assertTrue(track['playing'])
        self.assertEqual(track['pos'], 22.)
        self.output.return_value = False
        self.info['ElapsedTime'] = 23.
        track = self.media.now_playing()
        self.assertFalse(track['playing'])
        self.assertEqual(track['pos'], 23.)

    def test_paused_time_is_not_added_when_cosmotune_resumes(self):
        self.request.localIsPlaying = lambda: False
        self.info['PlaybackRate'] = 0.
        self.output.return_value = False
        self.assertEqual(self.media.now_playing()['pos'], 12.)
        self.output.return_value = True
        with patch.object(self.media.time, 'time', return_value=1080.):
            track = self.media.now_playing()
            self.assertTrue(track['playing'])
            self.assertEqual(track['pos'], 12.)

    def test_other_apps_can_output_sound_with_a_paused_song(self):
        self.client.bundleIdentifier = lambda: 'example.browser'
        self.request.localIsPlaying = lambda: False
        self.output.return_value = True
        self.assertFalse(self.media.now_playing()['playing'])
        self.output.assert_not_called()

    def test_commands_only_reach_the_expected_player(self):
        events = []
        commands = dict(MRMediaRemoteSetElapsedTime=lambda t: events.append(('seek', t)),
                        MRMediaRemoteSendCommand=lambda code, options: events.append(code) is None)
        with patch.object(self.media, 'controls', return_value=commands):
            for action in ('play','next','previous','seek'):
                self.media.remote_command('com.cosmotune.app', action, 12.5)
            with self.assertRaises(RuntimeError):
                self.media.remote_command('example.browser', 'play', 0)
        self.assertEqual(events, [2,4,5,('seek',12.5)])


if __name__ == '__main__':
    unittest.main()
