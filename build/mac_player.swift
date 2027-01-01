// A small player for tests. It plays a quiet tone, tells macOS its song and writes down every command it gets.
import AppKit
import AVFoundation
import MediaPlayer
final class Player: NSObject, NSApplicationDelegate {
    let out = CommandLine.arguments[1], tone = CommandLine.arguments[2], title = CommandLine.arguments[3]
    var sound: AVAudioPlayer!, pos = 12.0
    func say(_ s: String) {
        let h = FileHandle(forWritingAtPath: out)!
        h.seekToEndOfFile(); h.write((s + "\n").data(using: .utf8)!); h.closeFile()
    }
    func tell() {
        let art = MPMediaItemArtwork(boundsSize: NSSize(width: 64, height: 64)) { size in
            NSImage(size: size, flipped: false) { r in NSColor.orange.setFill(); r.fill(); return true }
        }
        let c = MPNowPlayingInfoCenter.default()
        c.nowPlayingInfo = [MPMediaItemPropertyTitle: title, MPMediaItemPropertyArtist: "Band", MPMediaItemPropertyPlaybackDuration: 120.0,
                            MPNowPlayingInfoPropertyElapsedPlaybackTime: pos, MPNowPlayingInfoPropertyPlaybackRate: sound.isPlaying ? 1.0 : 0.0,
                            MPMediaItemPropertyArtwork: art]
        c.playbackState = sound.isPlaying ? .playing : .paused
    }
    func applicationDidFinishLaunching(_ n: Notification) {
        sound = try! AVAudioPlayer(contentsOf: URL(fileURLWithPath: tone)); sound.numberOfLoops = -1; sound.volume = 0.05
        let r = MPRemoteCommandCenter.shared()
        r.playCommand.addTarget { _ in self.sound.play(); self.tell(); self.say("play"); return .success }
        r.pauseCommand.addTarget { _ in self.sound.pause(); self.tell(); self.say("pause"); return .success }
        r.togglePlayPauseCommand.addTarget { _ in
            if self.sound.isPlaying { self.sound.pause() } else { self.sound.play() }
            self.tell(); self.say("toggle"); return .success }
        r.nextTrackCommand.addTarget { _ in self.say("next"); return .success }
        r.previousTrackCommand.addTarget { _ in self.say("previous"); return .success }
        r.changePlaybackPositionCommand.addTarget { e in
            self.pos = (e as! MPChangePlaybackPositionCommandEvent).positionTime; self.tell(); self.say("seek \(Int(self.pos))"); return .success }
        say("started \(sound.play())"); tell()
    }
}
let app = NSApplication.shared, player = Player()
app.delegate = player; app.setActivationPolicy(.regular); app.run()
