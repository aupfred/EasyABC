#!/usr/bin/env python

#FAU 20201229: Build a midiplayer for EasyABC based on mplay, to be used on Mac

from __future__ import unicode_literals
import re
import os
import io
import os.path
import wx
import wx.media
import time
import sys
import threading
PY3 = sys.version_info.major > 2
from midiplayer import MidiPlayer
from mplay.smf_easyabc import read, play, fileinfo, songinfo, beatinfo, lyrics, chordinfo, \
    setsong, channelinfo, setchannel, families, instruments, songposition

if sys.platform == 'darwin':
    from mplay.darwinmidi import midiDevice
#elif sys.platform == 'win32':
#    from mplay.win32midi import midiDevice
#elif sys.platform == 'linux2':
#    from mplay.linux2midi import midiDevice



class MPlaySMFPlayer(MidiPlayer):
    def __init__(self, parent_window=None, backend=None):
        super(MPlaySMFPlayer, self).__init__()
        self.device = midiDevice()
        self.pause = False
        self.midi_file = None
        self.is_play_started = False
        self.is_really_playing = False
        self.__PlaybackRate = 1.0
        #FAU:MIDIPLAY: thread + flag for the loop playback (to be set before play)
        self.loop_midi_playback = False
        self._play_thread = None

    def _play_loop(self):
        """Main loop to play midi in a thread independently from UI.
        the MIDI rendering is not depending on the ui event management."""
        while self.is_play_started:
            if self.pause:
                time.sleep(0.01)
                continue
            try:
                delta = play(self.midi_file, self.device, True)
            except Exception:
                delta = 0
            if not self.is_play_started:      # Stop() requested need to exit
                break
            if delta == 0:                    # End of tune
                if self.loop_midi_playback:
                    self.Seek(0)
                    continue
                self.is_play_started = False
                self.is_really_playing = False
                break

    def Load(self, path):
        if os.path.exists(path):
            self.midi_file = read(path)
            #FAU:MIDIPLAY: 20250125 Add the call to the EasyABC event
            self.OnAfterLoad.fire()
            return True
        return False


    def Play(self):
        if not self.is_play_started:
            self.is_play_started = True
            self._play_thread = threading.Thread(target=self._play_loop, daemon=True)
            self._play_thread.start()
            return 0
        else:
            self.Pause()
            return 0.04

    #FAU 20201229: Function is added to allow playing on timer Play() is used to keep same interface for EasyABC for the pause feature
    #FAU 20261220: Shall not be used anymore as going to play loop
    def IdlePlay(self):
        if self.is_playing:
            delta = play(self.midi_file, self.device, False)
            self.is_really_playing = True
            #if delta == 0:
            #    self.OnAfterStop.fire()
            return delta
        else:
            return 0.04
        
    def Pause(self):
        setsong(self.midi_file, action='pause')
        self.pause = not self.pause

    def Stop(self):
        if self.midi_file is None:
            return
        self.is_play_started = False
        self.is_really_playing = False
        setsong(self.midi_file, action='exit')
        self.pause = False

    def Seek(self, time):
        if self.midi_file is None or time > self.Length() or time < 0:
            return
        setsong(self.midi_file, goto=time)

    def Length(self):
        return self.midi_file.playing_time-960

    def Tell(self):
        return self.midi_file.getsongposition()

    @property
    def PlaybackRate(self):
        return self.__PlaybackRate

    @PlaybackRate.setter
    def PlaybackRate(self, value):
        if self.is_playing or wx.Platform != "__WXMAC__": # after setting playbackrate on Windows the self.mc.GetState() becomes MEDIASTATE_STOPPED
            self.__PlaybackRate = value
            setsong(self.midi_file, multibpm=value)

    @property
    def is_playing(self):
        return self.is_play_started and not self.is_paused

    @property
    def is_paused(self):
        return self.pause

    @property
    def supports_tempo_change_while_playing(self):
        return True

    @property
    def unit_is_midi_tick(self):
        return True
    
    @property
    def get_songinfo(self):
        return songinfo(self.midi_file)

