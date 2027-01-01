"""The system player and the two scriptable players, without touching real playback."""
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
