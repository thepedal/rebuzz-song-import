// SPDX-License-Identifier: GPL-3.0-or-later
// Pedal 30-band - 30 band graphic equaliser for ReBuzz
// Copyright (C) 2026 thepedal
//
// This program is free software: you can redistribute it and/or modify it
// under the terms of the GNU General Public License as published by the Free
// Software Foundation, either version 3 of the License, or (at your option)
// any later version.
//
// This program is distributed in the hope that it will be useful, but WITHOUT
// ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
// FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
// more details. You should have received a copy of the GNU General Public
// License along with this program. If not, see <https://www.gnu.org/licenses/>.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Windows;
using Buzz.MachineInterface;
using BuzzGUI.Common;
using BuzzGUI.Interfaces;

namespace Pedal.ThirtyBand
{
    [MachineDecl(Name = "Pedal 30-band", ShortName = "30-band", Author = "thepedal", MaxTracks = 0)]
    public class Pedal30BandMachine : IBuzzMachine
    {
        internal const string Version = "1.0.0";

        readonly IBuzzMachineHost host;
        readonly ThirtyBandEngine engine = new ThirtyBandEngine();

        // raw parameter values, kept for the property getters
        int enable = 1, inputGain = 95, highpass = 0, bandwidth = 8;
        readonly int[] band = new int[ThirtyBandEngine.Bands];   // 0 = 20 Hz ... 29 = 20 kHz

        float[] scratch = new float[2 * 256];

        public Pedal30BandMachine(IBuzzMachineHost host)
        {
            this.host = host;
            for (int i = 0; i < band.Length; i++) band[i] = 128;
        }

        // ---------------------------------------------------------------
        // Parameters. Names, order, ranges and defaults are fixed: songs and
        // presets depend on them. Append new parameters at the end only.
        // The band parameters reach 255, so ReBuzz stores them as words.
        // ---------------------------------------------------------------

        [ParameterDecl(Name = "Enable", Description = "Enable or bypass effect",
            MinValue = 0, MaxValue = 1, DefValue = 1)]
        public int Enable { get => enable; set { enable = value; engine.SetEnable(value); } }

        [ParameterDecl(Name = "Input gain.", Description = "Input volume gain",
            MinValue = 0, MaxValue = 127, DefValue = 95)]
        public int InputGain { get => inputGain; set { inputGain = value; engine.SetInputGain(value); } }

        [ParameterDecl(Name = "20000 Hz", Description = "Cut or boost at 20000 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band20000 { get => band[29]; set => SetBand(29, value); }

        [ParameterDecl(Name = "15800 Hz", Description = "Cut or boost at 15800 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band15800 { get => band[28]; set => SetBand(28, value); }

        [ParameterDecl(Name = "12400 Hz", Description = "Cut or boost at 12400 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band12400 { get => band[27]; set => SetBand(27, value); }

        [ParameterDecl(Name = " 9800 Hz", Description = "Cut or boost at 9800 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band9800 { get => band[26]; set => SetBand(26, value); }

        [ParameterDecl(Name = " 7700 Hz", Description = "Cut or boost at 7700 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band7700 { get => band[25]; set => SetBand(25, value); }

        [ParameterDecl(Name = " 6100 Hz", Description = "Cut or boost at 6100 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band6100 { get => band[24]; set => SetBand(24, value); }

        [ParameterDecl(Name = " 4800 Hz", Description = "Cut or boost at 4800 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band4800 { get => band[23]; set => SetBand(23, value); }

        [ParameterDecl(Name = " 3800 Hz", Description = "Cut or boost at 3800 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band3800 { get => band[22]; set => SetBand(22, value); }

        [ParameterDecl(Name = " 2970 Hz", Description = "Cut or boost at 2970 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band2970 { get => band[21]; set => SetBand(21, value); }

        [ParameterDecl(Name = " 2340 Hz", Description = "Cut or boost at 2340 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band2340 { get => band[20]; set => SetBand(20, value); }

        [ParameterDecl(Name = " 1850 Hz", Description = "Cut or boost at 1850 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band1850 { get => band[19]; set => SetBand(19, value); }

        [ParameterDecl(Name = " 1460 Hz", Description = "Cut or boost at 1460 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band1460 { get => band[18]; set => SetBand(18, value); }

        [ParameterDecl(Name = " 1150 Hz", Description = "Cut or boost at 1150 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band1150 { get => band[17]; set => SetBand(17, value); }

        [ParameterDecl(Name = "  900 Hz", Description = "Cut or boost at 900 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band900 { get => band[16]; set => SetBand(16, value); }

        [ParameterDecl(Name = "  710 Hz", Description = "Cut or boost at 710 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band710 { get => band[15]; set => SetBand(15, value); }

        [ParameterDecl(Name = "  560 Hz", Description = "Cut or boost at 560 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band560 { get => band[14]; set => SetBand(14, value); }

        [ParameterDecl(Name = "  440 Hz", Description = "Cut or boost at 440 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band440 { get => band[13]; set => SetBand(13, value); }

        [ParameterDecl(Name = "  350 Hz", Description = "Cut or boost at 350 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band350 { get => band[12]; set => SetBand(12, value); }

        [ParameterDecl(Name = "  275 Hz", Description = "Cut or boost at 275 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band275 { get => band[11]; set => SetBand(11, value); }

        [ParameterDecl(Name = "  217 Hz", Description = "Cut or boost at 217 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band217 { get => band[10]; set => SetBand(10, value); }

        [ParameterDecl(Name = "  171 Hz", Description = "Cut or boost at 171 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band171 { get => band[9]; set => SetBand(9, value); }

        [ParameterDecl(Name = "  134 Hz", Description = "Cut or boost at 134 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band134 { get => band[8]; set => SetBand(8, value); }

        [ParameterDecl(Name = "  106 Hz", Description = "Cut or boost at 106 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band106 { get => band[7]; set => SetBand(7, value); }

        [ParameterDecl(Name = "   84 Hz", Description = "Cut or boost at 84 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band84 { get => band[6]; set => SetBand(6, value); }

        [ParameterDecl(Name = "   66 Hz", Description = "Cut or boost at 66 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band66 { get => band[5]; set => SetBand(5, value); }

        [ParameterDecl(Name = "   52 Hz", Description = "Cut or boost at 52 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band52 { get => band[4]; set => SetBand(4, value); }

        [ParameterDecl(Name = "   41 Hz", Description = "Cut or boost at 41 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band41 { get => band[3]; set => SetBand(3, value); }

        [ParameterDecl(Name = "   32 Hz", Description = "Cut or boost at 32 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band32 { get => band[2]; set => SetBand(2, value); }

        [ParameterDecl(Name = "   25 Hz", Description = "Cut or boost at 25 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band25 { get => band[1]; set => SetBand(1, value); }

        [ParameterDecl(Name = "   20 Hz", Description = "Cut or boost at 20 Hz, 128 is flat",
            MinValue = 1, MaxValue = 255, DefValue = 128)]
        public int Band20 { get => band[0]; set => SetBand(0, value); }

        [ParameterDecl(Name = "Highpass", Description = "Highpass filter and DC remover, 0 is off",
            MinValue = 0, MaxValue = 127, DefValue = 0)]
        public int Highpass { get => highpass; set { highpass = value; engine.SetHighpass(value); } }

        [ParameterDecl(Name = "Bandwidth", Description = "Bandwidth of each frequency band",
            MinValue = 0, MaxValue = 15, DefValue = 8)]
        public int Bandwidth { get => bandwidth; set { bandwidth = value; engine.SetBandwidth(value); } }

        void SetBand(int index, int value)
        {
            band[index] = value;
            engine.SetBand(index, value);
        }

        // ---------------------------------------------------------------
        // Parameter display
        // ---------------------------------------------------------------

        public string DescribeValue(IParameter parameter, int value)
        {
            if (parameter == null) return null;
            return Describe(parameter.IndexInGroup, value);
        }

        internal static string Describe(int index, int value)
        {
            var inv = CultureInfo.InvariantCulture;
            switch (index)
            {
                case 0:
                    return value == 0 ? "OFF" : "ON";
                case 1:
                    if (value <= 0) return "OFF";
                    double db = 20.0 * Math.Log10(ThirtyBandEngine.GainFromValue(value));
                    return ((float)db).ToString("+0.0;-0.0;+0.0", inv) + " dB";
                case 32:
                    if (value <= 0) return "OFF";
                    return ThirtyBandEngine.HighpassHzFromValue(value).ToString(inv) + " Hz";
                case 33:
                    return ThirtyBandEngine.WidthFromValue(value).ToString("0.0", inv) + " oct";
                default:
                    if (index < 2 || index > 31) return null;
                    if (value == 128) return "OFF";
                    return ThirtyBandEngine.BandDbFromValue(value).ToString("+0.0;-0.0;+0.0", inv) + " dB";
            }
        }

        // ---------------------------------------------------------------
        // Audio
        // ---------------------------------------------------------------

        public bool Work(Sample[] output, Sample[] input, int n, WorkModes mode)
        {
            if (output == null || input == null || n <= 0) return false;

            if (scratch.Length < n * 2) scratch = new float[n * 2];
            float[] buf = scratch;

            bool silent = true;
            for (int i = 0; i < n; i++)
            {
                float l = input[i].L, r = input[i].R;
                buf[2 * i] = l;
                buf[2 * i + 1] = r;
                if (l != 0f || r != 0f) silent = false;
            }

            int rate = host?.MasterInfo?.SamplesPerSec ?? 0;
            if (rate > 0) engine.SampleRate = rate;

            if (engine.Process(buf, n))
            {
                for (int i = 0; i < n; i++)
                {
                    output[i].L = buf[2 * i];
                    output[i].R = buf[2 * i + 1];
                }
                return true;
            }

            // Idle. ReBuzz forwards the input when an effect returns false, so
            // that is only right when the input really is silence.
            if (silent) return false;
            for (int i = 0; i < n; i++) { output[i].L = 0f; output[i].R = 0f; }
            return true;
        }

        // ---------------------------------------------------------------
        // Right-click menu
        // ---------------------------------------------------------------

        internal static string AboutText =>
            "Pedal 30-band   v" + Version + "\n\n" +
            "30 band graphic equaliser: 18 dB of cut or boost per band,\n" +
            "adjustable bandwidth, input gain and a 12 dB per octave high-pass.\n\n" +
            "Copyright (C) 2026 thepedal\n" +
            "Free software under the GNU General Public License,\n" +
            "version 3 or later. It comes with no warranty.";

        public IEnumerable<IMenuItem> Commands
        {
            get
            {
                yield return new MenuItemVM()
                {
                    Text = "About...",
                    Command = new SimpleCommand()
                    {
                        CanExecuteDelegate = p => true,
                        ExecuteDelegate = p => MessageBox.Show(AboutText, "About Pedal 30-band")
                    }
                };
            }
        }
    }
}
