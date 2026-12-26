# SPDX-License-Identifier: GPL-2.0-only
"""Check MT6991 UL7 mixer and hostless SRC capture graph against driver tables."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_driver(name):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', (ROOT / name).read_text(), flags=re.S)


def table(source, name):
    match = re.search(r'\b' + re.escape(name) + r'\[\]\s*=\s*\{(.*?)\n\};', source, re.S)
    if not match:
        raise AssertionError(f'Missing driver table: {name}')
    return match[1]


class DapmRoutes(unittest.TestCase):
    def test_ul7_mixer_routes(self):
        pcm = read_driver('mt6991-afe-pcm.c')
        widgets = table(pcm, 'mt6991_memif_widgets')
        routes = table(pcm, 'mt6991_memif_routes')
        for channel in (1, 2):
            sink = f'UL7_CH{channel}'
            mixer = f'memif_ul7_ch{channel}_mix'
            with self.subTest(sink=sink):
                self.assertRegex(widgets, rf'SND_SOC_DAPM_MIXER\("{sink}",[^)]*\b{mixer},')
                controls = set(re.findall(r'SOC_DAPM_SINGLE_AUTODISABLE\("([^"]+)"',
                                          table(pcm, mixer)))
                links = re.findall(rf'\{{\s*"{sink}",\s*"([^"]+)",\s*"([^"]+)"', routes)
                self.assertTrue(links, f'No capture routes to {sink}')
                for n, mux in enumerate(('ADDA_UL_Mux', 'ADDA_UL_Mux',
                                         'ADDA_CH34_UL_Mux', 'ADDA_CH34_UL_Mux'), 1):
                    self.assertIn((f'ADDA_UL_CH{n}', mux), links)
                self.assertEqual({control for control, _ in links} - controls, set())

    def test_hostless_src_capture_routes(self):
        host = read_driver('mt6991-dai-hostless.c')
        driver = table(host, 'mtk_dai_hostless_driver')
        capture = re.findall(r'\.capture\s*=\s*\{[^}]*?\.stream_name\s*=\s*"([^"]+)"',
                             driver)
        ports = {name for name in capture if re.fullmatch(r'Hostless_(HW_)?SRC_\d+(_IN)?_UL', name)}
        routes = table(host, 'mtk_dai_hostless_routes')
        links = re.findall(r'\{\s*"([^"]+)",\s*NULL,\s*"HW_SRC_(\d+)_Out"', routes)
        self.assertIn(('Hostless_SRC_3_UL', '3'), links)
        self.assertEqual({sink for sink, _ in links}, ports)
        for sink, number in links:
            self.assertRegex(sink, rf'^Hostless_(HW_)?SRC_{number}(_IN)?_UL$')


if __name__ == '__main__':
    unittest.main()
