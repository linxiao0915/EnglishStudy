using System;
using System.IO;
using System.Linq;
using System.Speech.Synthesis;
using System.Text;

class Speak {
    static int Main(string[] args) {
        try {
            using (var synth = new SpeechSynthesizer()) {
                var voices = synth.GetInstalledVoices().Where(v => v.Enabled)
                    .Select(v => v.VoiceInfo).Where(v => v.Culture.TwoLetterISOLanguageName == "en");
                var voice = voices.FirstOrDefault(v => v.Culture.Name == args[0]) ?? voices.FirstOrDefault();
                if (voice == null) return 2;
                synth.SelectVoice(voice.Name);
                synth.SetOutputToWaveFile(args[1]);
                var text = new StreamReader(Console.OpenStandardInput(), Encoding.UTF8).ReadToEnd();
                synth.Speak(text);
            }
            return 0;
        } catch (Exception) { return 1; }
    }
}
